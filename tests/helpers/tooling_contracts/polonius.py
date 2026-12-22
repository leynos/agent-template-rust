"""Assert rendered Polonius toolchain and documentation contracts."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from typing import Any

from tests.helpers.generated_files import (
    parse_yaml_mapping,
    require_mapping,
    require_sequence,
)

# Polonius Alpha is the default from this nightly, so no flag selects it. The
# flag must stay out of every rendered compile path.
POLONIUS_FLAG = "-Zpolonius=next"
POLONIUS_DEFAULT_NIGHTLY = "2026-08-06"
RUSTFLAGS_PASSTHROUGH_REVISION = "1123a35f1cc7810f65bfffa5ea4c8b981d6c0090"
_SETUP_RUST_USES_RE = re.compile(
    r"^leynos/shared-actions/\.github/actions/setup-rust@[0-9a-f]{40}$"
)
_SHARED_ACTION_USES_RE = re.compile(
    r"uses:\s+(?P<reference>leynos/shared-actions/[^\s]+)"
)


def _workflow_steps(workflow: str, job_name: str) -> list[dict[str, Any]]:
    """Return the mapping steps from a rendered workflow job."""
    parsed = parse_yaml_mapping(workflow, f"{job_name} workflow")
    jobs = require_mapping(parsed, "jobs", f"{job_name} workflow")
    job = require_mapping(jobs, job_name, f"{job_name} workflow jobs")
    steps = require_sequence(job, "steps", f"{job_name} workflow job")
    return [step for step in steps if isinstance(step, dict)]


def _named_step(workflow: str, job_name: str, step_name: str) -> dict[str, Any]:
    """Return one named step from a rendered workflow."""
    matches = [
        step
        for step in _workflow_steps(workflow, job_name)
        if step.get("name") == step_name
    ]
    assert len(matches) == 1, f"expected one {step_name!r} step in {job_name}"
    return matches[0]


def _setup_rust_step(workflow: str, job_name: str) -> dict[str, Any]:
    """Return the setup-rust step from a rendered workflow job."""
    matches = [
        step
        for step in _workflow_steps(workflow, job_name)
        if _SETUP_RUST_USES_RE.fullmatch(str(step.get("uses", "")))
    ]
    assert len(matches) == 1, f"expected one setup-rust step in {job_name} workflow"
    return matches[0]


def _assert_setup_rust_rustflags(
    workflow: str, job_name: str, *, enabled: bool
) -> None:
    """Assert setup-rust receives `-D warnings` in every configuration."""
    setup = _setup_rust_step(workflow, job_name)
    setup_inputs = require_mapping(setup, "with", f"{job_name} setup-rust step")
    expected = "-D warnings"
    actual = setup_inputs.get("rustflags")
    assert actual == expected, (
        f"expected {job_name} setup-rust rustflags to be {expected!r}, got {actual!r}"
    )


def _assert_rust_setup_log(workflow: str, job_name: str) -> None:
    """Assert post-setup diagnostics expose only bounded Rust configuration."""
    log_step = _named_step(workflow, job_name, "Log Rust compiler configuration")
    actual = str(log_step.get("run", "")).splitlines()
    expected = ["rustc --version", "printf 'Base RUSTFLAGS: %s\\n' \"$RUSTFLAGS\""]
    assert actual == expected, (
        f"expected {job_name} Rust setup log commands to be {expected!r}, "
        f"got {actual!r}"
    )


def _assert_cargo_config(cargo_config: str, *, enabled: bool, dev_target: str) -> None:
    """Assert Cargo's rustflags carry no Polonius or Cranelift flag."""
    config = tomllib.loads(cargo_config)
    build_flags = config.get("build", {}).get("rustflags", [])
    rustdoc_flags = config.get("build", {}).get("rustdocflags", [])
    assert POLONIUS_FLAG not in build_flags, (
        "expected build.rustflags to omit the Polonius flag: Alpha is the default"
    )
    assert not rustdoc_flags, "expected no build.rustdocflags"
    assert "cranelift" not in cargo_config, "expected LLVM to be the only backend"
    assert "-Zthreads=8" in build_flags, (
        "expected development builds to run the rustc frontend on eight threads"
    )
    if "linux" not in dev_target:
        return
    linux_table = config["target"].get('cfg(target_os = "linux")')
    assert linux_table is not None, (
        "expected the Linux cfg table that supplies the mold link flag"
    )
    # The linker and the flag that needs it live in one table: a target that
    # receives `-fuse-ld=mold` must also receive the driver that accepts it,
    # and the `cfg` table matches every Linux target rather than the requested
    # development triple alone.
    assert linux_table.get("linker") == "clang", (
        "expected the Linux cfg table to select the clang driver for mold"
    )
    target_flags = linux_table["rustflags"]
    assert POLONIUS_FLAG not in target_flags, (
        "expected the Linux target rustflags to omit the Polonius flag"
    )
    assert "-Clink-arg=-fuse-ld=mold" in target_flags, (
        "expected the Linux cfg table to select the mold linker"
    )
    assert "-Zthreads=8" in target_flags, (
        "expected the Linux cfg table to repeat '-Zthreads=8', because a "
        "matching target table replaces build.rustflags"
    )
    assert set(config["target"]) == {'cfg(target_os = "linux")'}, (
        "expected the Linux cfg table to be the only target override, so every "
        "other target keeps its platform linker"
    )


def _assert_makefile(makefile: str, *, enabled: bool, dev_target: str) -> None:
    """Assert every generated compile path preserves the selected flag."""
    assert "POLONIUS_FLAGS" not in makefile, "expected no Polonius flag variable"
    assert POLONIUS_FLAG not in makefile
    assert "cranelift" not in makefile.lower(), "expected LLVM to be the only backend"
    assert (
        "COVERAGE_RUST_FLAGS ?= $(RUST_FLAGS) -C link-arg=$(COVERAGE_LINKER_FLAGS)"
    ) in makefile, "expected coverage to compose its own flag route"
    assert (
        "DEV_RUST_FLAGS ?= $(RUST_FLAGS) $(DEV_CODEGEN_FLAGS) $(DEV_LINKER_FLAGS)"
        in makefile
    ), "expected development builds to compose codegen and linker flags"
    assert "DEV_CODEGEN_FLAGS ?= -Zthreads=8\n" in makefile
    assert "WHITAKER_RUST_FLAGS ?= $(RUST_FLAGS)\n" in makefile, (
        "expected Whitaker to compose its own flag route"
    )
    assert "RELEASE_RUST_FLAGS ?=\n" in makefile, (
        "expected release to compose its own, empty, flag route"
    )
    assert "RUSTDOC_FLAGS ?=" in makefile
    assert "RUSTDOC_FLAGS := --cfg docsrs -D warnings $(RUSTDOC_FLAGS)" in makefile, (
        "RUSTDOC_FLAGS must require -D warnings while preserving inherited flags"
    )
    _assert_development_linker(makefile, dev_target=dev_target)
    _assert_compile_recipes(makefile)
    _assert_rustdoc_recipes(makefile)


def _assert_development_linker(makefile: str, *, dev_target: str) -> None:
    """Assert development linker selection follows the target platform."""
    linker_default = next(
        line for line in makefile.splitlines() if line.startswith("DEV_LINKER_FLAGS ?=")
    )
    if "linux" in dev_target:
        assert "$(filter Linux,$(shell uname -s))" in linker_default
        assert "-fuse-ld=mold" in linker_default
    else:
        assert linker_default == "DEV_LINKER_FLAGS ?="


def _assert_compile_recipes(makefile: str) -> None:
    """Assert every compilation recipe uses its composed flag route."""
    compile_lines = [
        line
        for line in makefile.splitlines()
        if "RUSTFLAGS=" in line and ("$(CARGO)" in line or "$(WHITAKER)" in line)
    ]
    assert compile_lines, "expected generated compile recipes to set RUSTFLAGS"
    composed_routes = (
        "$(DEV_RUST_FLAGS)",
        "$(COVERAGE_RUST_FLAGS)",
        "$(WHITAKER_RUST_FLAGS)",
        "$(RELEASE_RUST_FLAGS)",
    )
    assert all(
        any(route in line for route in composed_routes) for line in compile_lines
    ), f"compile recipes must use composed Rust flags: {compile_lines!r}"
    _assert_specialized_recipes(makefile)


def _assert_specialized_recipes(makefile: str) -> None:
    """Assert nondevelopment recipes select independent compiler flags."""
    coverage_recipe = makefile.partition("coverage:")[2].partition("\n\n")[0]
    assert 'RUSTFLAGS="$(COVERAGE_RUST_FLAGS)"' in coverage_recipe, (
        "coverage recipe must use composed coverage Rust flags"
    )
    whitaker_recipe = next(
        line
        for line in makefile.splitlines()
        if "$(WHITAKER)" in line and "RUSTFLAGS=" in line
    )
    assert 'RUSTFLAGS="$(WHITAKER_RUST_FLAGS)"' in whitaker_recipe, (
        "Whitaker must use its own flag route"
    )
    release_recipe = next(
        line for line in makefile.splitlines() if "$(RELEASE_CARGO)" in line
    )
    assert 'RUSTFLAGS="$(RELEASE_RUST_FLAGS)"' in release_recipe, (
        "release must use its own flag route"
    )
    for route_name, recipe in (
        ("Whitaker", whitaker_recipe),
        ("coverage", coverage_recipe),
        ("release", release_recipe),
    ):
        assert "codegen" not in recipe, (
            f"{route_name} must stay free of the development codegen backend"
        )


def _assert_rustdoc_recipes(makefile: str) -> None:
    """Assert documentation recipes preserve inherited rustdoc flags."""
    rustdoc_lines = [
        line
        for line in makefile.splitlines()
        if "$(CARGO) test --doc" in line or "$(CARGO) doc" in line
    ]
    assert len(rustdoc_lines) == 2, (
        f"expected exactly two rustdoc recipes, got: {rustdoc_lines!r}"
    )
    assert all('RUSTDOCFLAGS="$(RUSTDOC_FLAGS)"' in line for line in rustdoc_lines), (
        f"rustdoc recipes must use composed rustdoc flags: {rustdoc_lines!r}"
    )


def _assert_coverage_workflow(workflow: str, job_name: str, *, enabled: bool) -> None:
    """Assert coverage's explicit flags carry `-D warnings` in every mode."""
    coverage_step = _named_step(workflow, job_name, "Test and Measure Coverage")
    env = require_mapping(coverage_step, "env", "coverage step")
    actual = str(env.get("RUSTFLAGS", ""))
    expected = "-D warnings -C link-arg=-fuse-ld=lld"
    assert actual == expected, (
        f"expected {job_name} coverage RUSTFLAGS to be {expected!r}, got {actual!r}"
    )
    expected_rustdoc = "--cfg docsrs -D warnings"
    actual_rustdoc = str(env.get("RUSTDOCFLAGS", ""))
    assert actual_rustdoc == expected_rustdoc, (
        f"expected {job_name} coverage RUSTDOCFLAGS to be {expected_rustdoc!r}, "
        f"got {actual_rustdoc!r}; the doctest run must use make test's flags"
    )
    log_step = _named_step(workflow, job_name, "Log coverage linker configuration")
    actual_log = str(log_step.get("run", ""))
    expected_log = f'echo "Coverage RUSTFLAGS: {expected}"'
    assert expected_log in actual_log, (
        f"expected {job_name} coverage log to contain {expected_log!r}, "
        f"got {actual_log!r}"
    )


def _assert_shared_action_passthrough_revision(
    workflow: str, workflow_name: str
) -> None:
    """Assert affected shared-action refs include the rustflags capability."""
    references = [
        match.group("reference")
        for match in _SHARED_ACTION_USES_RE.finditer(workflow)
        if "/.github/actions/setup-rust@" in match.group("reference")
    ]
    assert references, f"expected shared setup-rust references in {workflow_name}"
    unexpected = [
        reference
        for reference in references
        if not reference.endswith(f"@{RUSTFLAGS_PASSTHROUGH_REVISION}")
    ]
    assert not unexpected, (
        f"expected {workflow_name} shared-action references to use rustflags "
        f"passthrough revision {RUSTFLAGS_PASSTHROUGH_REVISION!r}, "
        f"got {unexpected!r}"
    )


def _assert_release_workflow(release_workflow: str, *, enabled: bool) -> None:
    """Assert release builds follow the project's borrow-checker mode."""
    setup = _setup_rust_step(release_workflow, "build")
    setup_inputs = require_mapping(setup, "with", "release setup-rust step")
    actual_toolchain = str(setup_inputs.get("toolchain", ""))
    expected_flags = ""
    # A Polonius release must use the same dated nightly as development,
    # because the source does not compile without the analysis.
    # `rust-toolchain.toml` is that toolchain's single source of truth, so the
    # input is empty and setup-rust installs whatever the file pins. A release
    # without Polonius overrides the file with stable, whose Cargo must parse
    # the generated configuration.
    expected_toolchain = "" if enabled else "stable"
    assert actual_toolchain == expected_toolchain, (
        "expected the release setup-rust toolchain input to be "
        f"{expected_toolchain!r}, got {actual_toolchain!r}"
    )
    assert setup_inputs.get("rustflags") == expected_flags, (
        "expected the release setup-rust input to carry only the flags its "
        f"borrow-checker mode needs, got {setup_inputs.get('rustflags')!r}"
    )
    cargo_toolchain = "" if enabled else "+stable "
    rustup_toolchain = "" if enabled else "--toolchain stable "
    expected_commands = {
        "Build release binary (cross)": f"cross {cargo_toolchain}build --release",
        "Build release binary (native)": f"cargo {cargo_toolchain}build --release",
    }
    for step_name, expected_command in expected_commands.items():
        build = _named_step(release_workflow, "build", step_name)
        actual_command = str(build.get("run", ""))
        assert expected_command in actual_command, (
            f"expected {step_name} command to contain {expected_command!r}, "
            f"got {actual_command!r}"
        )
        build_env = require_mapping(build, "env", f"{step_name} step")
        assert build_env.get("RUSTFLAGS") == expected_flags, (
            f"expected {step_name} to carry only its mode's flags, "
            f"got {build_env.get('RUSTFLAGS')!r}"
        )
    native_target = _named_step(release_workflow, "build", "Add native target")
    expected_rustup = f'rustup target add {rustup_toolchain}"${{{{ matrix.target }}}}"'
    assert expected_rustup in str(native_target.get("run", "")), (
        "expected the native leg to add its target to the release toolchain, "
        f"got {native_target.get('run')!r}"
    )
    cross = _named_step(release_workflow, "build", "Build release binary (cross)")
    cross_env = require_mapping(cross, "env", "cross release step")
    assert cross_env.get("CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER") == "cc", (
        "expected the cross image's host triple to link with gcc, because the "
        "container has no clang"
    )
    # The generated Cargo configuration selects clang for every Linux target,
    # and the cross image has gcc only. The override is written per matrix
    # target because its variable name carries the target, and it is limited to
    # Linux legs so the Windows and FreeBSD legs keep their default linker.
    linker_step = _named_step(release_workflow, "build", "Select the cross linker")
    assert linker_step.get("if") == (
        "matrix.builder == 'cross' && contains(matrix.target, 'linux')"
    ), (
        "expected the cross linker override to be limited to cross-built Linux "
        f"targets, got {linker_step.get('if')!r}"
    )
    linker_run = str(linker_step.get("run", ""))
    assert "CARGO_TARGET_%s_LINKER=%s" in linker_run, (
        "expected the cross linker step to override the matrix target's linker"
    )
    assert "aarch64-*) linker=aarch64-linux-gnu-gcc" in linker_run, (
        "expected the AArch64 leg to keep the image's target-prefixed gcc, "
        "because the image also installs a host compiler called cc"
    )
    assert "$GITHUB_ENV" in linker_run, (
        "expected the cross linker override to reach later steps"
    )
    for development_flag in ("-Zthreads=8", "cranelift", POLONIUS_FLAG):
        assert development_flag not in release_workflow, (
            f"expected the release workflow to omit {development_flag!r}"
        )
    _assert_rust_setup_log(release_workflow, "build")


@dataclass(frozen=True)
class RustConfiguration:
    """Rendered Rust configuration files.

    Attributes
    ----------
    dev_target : str
        Development target triple.
    cargo_config : str
        Rendered Cargo configuration.
    makefile : str
        Generated Make targets.
    rust_toolchain : str
        Pinned Rust toolchain and components.
    """

    dev_target: str
    cargo_config: str
    makefile: str
    rust_toolchain: str


@dataclass(frozen=True)
class RustWorkflows:
    """Rendered workflows that compile Rust.

    Attributes
    ----------
    ci_workflow : str
        Continuous integration workflow.
    coverage_main_workflow : str
        Coverage upload workflow.
    audit_workflow : str
        Dependency audit workflow.
    release_workflow : str | None
        Release workflow, or None when no workflow was rendered.
    """

    ci_workflow: str
    coverage_main_workflow: str
    audit_workflow: str
    release_workflow: str | None


@dataclass(frozen=True)
class PoloniusDocumentation:
    """Rendered documentation surfaces that describe Polonius.

    Attributes
    ----------
    agents : str
        Contents of AGENTS.md.
    readme : str
        Contents of README.md.
    docs_contents : str
        Contents of docs/contents.md.
    repository_layout : str
        Contents of docs/repository-layout.md.
    developers_guide : str
        Contents of docs/developers-guide.md.
    users_guide : str
        Contents of docs/users-guide.md.
    polonius_doc : str | None
        Polonius guide, or None when the guide is absent.
    """

    agents: str
    readme: str
    docs_contents: str
    repository_layout: str
    developers_guide: str
    users_guide: str
    polonius_doc: str | None


def assert_polonius_toolchain_contracts(
    *,
    enabled: bool,
    configuration: RustConfiguration,
    workflows: RustWorkflows,
    documentation: PoloniusDocumentation,
) -> None:
    """Assert Polonius selection across configuration, workflows and guidance.

    Parameters
    ----------
    enabled : bool
        Whether the rendered project should document Polonius.
    configuration : RustConfiguration
        Target and build settings to check.
    workflows : RustWorkflows
        Workflow definitions for each generated build route.
    documentation : PoloniusDocumentation
        Contributor and user guidance for the selected mode.

    Raises
    ------
    AssertionError
        If a rendered file violates the expected toolchain or guidance contract.
    """
    _assert_build_configuration(
        configuration, workflows, enabled=enabled, dev_target=configuration.dev_target
    )
    _assert_polonius_documentation(
        configuration.rust_toolchain, documentation, enabled=enabled
    )


def _assert_build_configuration(
    configuration: RustConfiguration,
    workflows: RustWorkflows,
    *,
    enabled: bool,
    dev_target: str,
) -> None:
    """Assert compilation routes and workflow inputs for the selected mode."""
    _assert_cargo_config(
        configuration.cargo_config, enabled=enabled, dev_target=dev_target
    )
    _assert_makefile(configuration.makefile, enabled=enabled, dev_target=dev_target)
    _assert_setup_rust_rustflags(workflows.ci_workflow, "build-test", enabled=enabled)
    _assert_setup_rust_rustflags(
        workflows.coverage_main_workflow, "coverage-upload", enabled=enabled
    )
    _assert_rust_setup_log(workflows.ci_workflow, "build-test")
    _assert_rust_setup_log(workflows.coverage_main_workflow, "coverage-upload")
    _assert_shared_action_passthrough_revision(workflows.ci_workflow, "CI workflow")
    _assert_shared_action_passthrough_revision(
        workflows.coverage_main_workflow, "coverage-main workflow"
    )
    _assert_shared_action_passthrough_revision(
        workflows.audit_workflow, "audit workflow"
    )
    _assert_coverage_workflow(workflows.ci_workflow, "build-test", enabled=enabled)
    _assert_coverage_workflow(
        workflows.coverage_main_workflow, "coverage-upload", enabled=enabled
    )
    if workflows.release_workflow is not None:
        _assert_shared_action_passthrough_revision(
            workflows.release_workflow, "release workflow"
        )
        _assert_release_workflow(workflows.release_workflow, enabled=enabled)


def _assert_polonius_documentation(
    rust_toolchain: str,
    documentation: PoloniusDocumentation,
    *,
    enabled: bool,
) -> None:
    """Assert enabled and disabled modes agree across all guidance surfaces."""
    if enabled:
        assert "Polonius alpha" in rust_toolchain, (
            "rust-toolchain.toml must explain the Polonius alpha default"
        )
        assert documentation.polonius_doc is not None, "missing docs/polonius.md"
        assert POLONIUS_DEFAULT_NIGHTLY in documentation.polonius_doc, (
            f"docs/polonius.md must identify nightly {POLONIUS_DEFAULT_NIGHTLY}"
        )
        assert "+stable" in documentation.polonius_doc, (
            "docs/polonius.md must describe the +stable fallback"
        )
    else:
        assert "Polonius" not in rust_toolchain, (
            "rust-toolchain.toml must omit Polonius guidance when disabled"
        )
        assert documentation.polonius_doc is None, "unexpected docs/polonius.md"
    for filename, surface in (
        ("AGENTS.md", documentation.agents),
        ("README.md", documentation.readme),
        ("docs/contents.md", documentation.docs_contents),
        ("docs/repository-layout.md", documentation.repository_layout),
        ("docs/developers-guide.md", documentation.developers_guide),
        ("docs/users-guide.md", documentation.users_guide),
    ):
        assert ("Polonius" in surface) == enabled, (
            f"{filename} has inconsistent Polonius guidance for {enabled=}"
        )
