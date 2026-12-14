"""Exercise the tested examples in the published migration guides."""

from __future__ import annotations

from pathlib import Path

import tomllib
import yaml

from tests.helpers.doc_examples import load_tested_examples

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_0_7_0_flag_examples_are_valid_and_consistent() -> None:
    """The before and after snippets parse, and the after drops the flags."""
    examples = load_tested_examples(REPO_ROOT / "docs/migrations/0.7.0.md")
    parsed = {
        name: tomllib.loads(body)
        for name, (language, body) in examples.items()
        if language == "toml"
    }
    assert set(parsed) == {
        "cargo-config-before",
        "cargo-config-after",
        "toolchain-before",
        "toolchain-after",
        "linux-target-before",
        "linux-target-after",
    }, "expected every published TOML example to be exercised"

    workflow = yaml.safe_load(examples["workflow-after"][1])
    assert all("-D warnings" in value for value in workflow.values())
    assert not any("polonius" in value for value in workflow.values())
    assert (
        "-Zpolonius=next" in yaml.safe_load(examples["workflow-before"][1])["RUSTFLAGS"]
    )
    make_after = examples["makefile-after"][1]
    assert "POLONIUS" not in make_after and "cranelift" not in make_after
    assert "cranelift" in examples["makefile-before"][1]

    before = parsed["cargo-config-before"]["build"]["rustflags"]
    after = parsed["cargo-config-after"]["build"]["rustflags"]
    assert "-Zpolonius=next" in before and "-Zpolonius=next" not in after
    assert "-Zcodegen-backend=cranelift" in before
    assert not any("cranelift" in flag for flag in after)

    linux_before = parsed["linux-target-before"]["target"]['cfg(target_os = "linux")']
    linux_after = parsed["linux-target-after"]["target"]['cfg(target_os = "linux")']
    assert "-Zpolonius=next" in linux_before["rustflags"]
    assert linux_after["rustflags"] == ["-Zthreads=8", "-Clink-arg=-fuse-ld=mold"]

    components_before = parsed["toolchain-before"]["components"]
    components_after = parsed["toolchain-after"]["components"]
    assert "rustc-codegen-cranelift-preview" in components_before
    assert components_after == [
        component for component in components_before if "cranelift" not in component
    ]
