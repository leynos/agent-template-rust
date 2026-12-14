"""Exercise the tested examples in the published migration guides."""

from __future__ import annotations

from pathlib import Path

import tomllib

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
    }, "expected every published example to be exercised"

    before = parsed["cargo-config-before"]["build"]["rustflags"]
    after = parsed["cargo-config-after"]["build"]["rustflags"]
    assert "-Zpolonius=next" in before and "-Zpolonius=next" not in after
    assert "-Zcodegen-backend=cranelift" in before
    assert not any("cranelift" in flag for flag in after)

    components_before = parsed["toolchain-before"]["components"]
    components_after = parsed["toolchain-after"]["components"]
    assert "rustc-codegen-cranelift-preview" in components_before
    assert components_after == [
        component for component in components_before if "cranelift" not in component
    ]
