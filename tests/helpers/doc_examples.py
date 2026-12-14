"""Load the tested examples from a published document.

Each fenced example must be preceded immediately by a marker comment,
``<!-- tested-example: <identifier> -->``. The loader fails on an unmarked
fence, an unterminated fence, a missing identifier or a duplicate identifier,
so the tests exercise the shipped text rather than a copied fixture.
"""

from __future__ import annotations

import re
from pathlib import Path

_MARKER = re.compile(r"^<!-- tested-example:\s*(?P<id>\S*)\s*-->$")
_FENCE = re.compile(r"^```(?P<lang>\w*)\s*$")


def load_tested_examples(path: Path) -> dict[str, tuple[str, str]]:
    """Return ``{identifier: (language, body)}`` for every fence in a document.

    Parameters
    ----------
    path : Path
        Markdown document to read.

    Returns
    -------
    dict[str, tuple[str, str]]
        Each example's fence language and body, keyed by identifier.

    Raises
    ------
    AssertionError
        If a fence is unmarked or unterminated, or an identifier is missing or
        duplicated.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    examples: dict[str, tuple[str, str]] = {}
    index = 0
    while index < len(lines):
        fence = _FENCE.match(lines[index])
        if fence is None:
            index += 1
            continue
        previous = [line for line in lines[:index] if line.strip()][-1:]
        marker = _MARKER.match(previous[0]) if previous else None
        assert marker is not None, f"unmarked fence at line {index + 1} of {path}"
        identifier = marker.group("id")
        assert identifier, f"missing identifier before line {index + 1} of {path}"
        assert identifier not in examples, f"duplicate identifier {identifier!r}"
        end = index + 1
        while end < len(lines) and lines[end].strip() != "```":
            end += 1
        assert end < len(lines), f"unterminated fence at line {index + 1} of {path}"
        examples[identifier] = (fence.group("lang"), "\n".join(lines[index + 1 : end]))
        index = end + 1
    return examples
