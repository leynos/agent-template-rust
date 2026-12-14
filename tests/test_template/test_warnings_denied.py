"""Tests that rendered workflows deny warnings in every Polonius configuration.

Polonius Alpha is the default on the pinned nightly, so no workflow carries a
Polonius flag, and `-D warnings` must never depend on the `enable_polonius`
answer. The shared `setup-rust` action's `rustflags` input, the coverage
`RUSTFLAGS` and the doctest `RUSTDOCFLAGS` are asserted in both `ci.yml` and
`coverage-main.yml`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pytest_copier.plugin import CopierFixture

from tests.helpers.generated_files import (
    parse_yaml_mapping,
    read_generated_text,
    require_mapping,
    require_sequence,
)
from tests.helpers.rendering import APP, render_project

WORKFLOWS = (
    ("ci.yml", "build-test"),
    ("coverage-main.yml", "coverage-upload"),
)


def _steps(workflow: str, job_name: str) -> list[dict[str, Any]]:
    """Return the steps of one job in a rendered workflow."""
    parsed = parse_yaml_mapping(workflow, job_name)
    jobs = require_mapping(parsed, "jobs", "workflow")
    job = require_mapping(jobs, job_name, "workflow jobs")
    return [
        step
        for step in require_sequence(job, "steps", job_name)
        if isinstance(step, dict)
    ]


@pytest.mark.parametrize("enable_polonius", [True, False], ids=["polonius", "nll"])
@pytest.mark.parametrize(("workflow_file", "job_name"), WORKFLOWS)
def test_workflows_deny_warnings_in_every_configuration(
    tmp_path: Path,
    copier: CopierFixture,
    enable_polonius: bool,
    workflow_file: str,
    job_name: str,
) -> None:
    """CI and coverage deny warnings whatever `enable_polonius` is."""
    project = render_project(
        tmp_path,
        copier,
        project_name="DenyWarnings",
        package_name="deny_warnings",
        flavour=APP,
        enable_polonius=enable_polonius,
    )
    text = read_generated_text(project / ".github/workflows" / workflow_file)
    steps = _steps(text, job_name)

    setup = [
        step
        for step in steps
        if "/.github/actions/setup-rust@" in str(step.get("uses", ""))
    ]
    assert len(setup) == 1, "expected one setup-rust step"
    assert require_mapping(setup[0], "with", "setup-rust").get("rustflags") == (
        "-D warnings"
    ), "expected setup-rust to deny warnings"

    coverage = [
        step for step in steps if step.get("name") == "Test and Measure Coverage"
    ]
    assert len(coverage) == 1, "expected one coverage step"
    env = require_mapping(coverage[0], "env", "coverage step")
    assert env.get("RUSTFLAGS") == "-D warnings -C link-arg=-fuse-ld=lld", env
    assert env.get("RUSTDOCFLAGS") == "--cfg docsrs -D warnings", env

    assert "-Zpolonius" not in text, "expected no Polonius flag in the workflow"
