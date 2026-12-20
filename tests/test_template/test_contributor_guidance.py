"""Rendered contributor guidance and decision-history contract tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest_copier.plugin import CopierFixture

from tests.helpers.generated_files import read_generated_text
from tests.helpers.rendering import render_project

# Each value is a complete rendered Markdown block: a heading line, a paragraph,
# or a top-level bullet without its "- " marker. Wrapped source lines are joined,
# so an inserted negation or altered wording no longer matches the contract.
PLAN_APPROVAL_AND_ROADMAP_BULLET = (
    "When plan approval is required, deliver the plan for review and wait for "
    "approval before implementation. Keep the active plan current, and mark "
    "relevant roadmap entries complete only after their acceptance criteria pass."
)

PLANNING_AND_BOUNDARY_GUIDANCE = (
    "## Planning and verification",
    (
        "For non-trivial work, prepare or update a self-contained ExecPlan using "
        "the available planning guidance. Identify the outcome, relevant roadmap "
        "and design references, prerequisites, scope exclusions, and observable "
        "acceptance criteria. Signpost relevant documentation and skills."
    ),
    (
        "Identify affected behavioural contracts, invariants, and failure modes "
        "before choosing the implementation. Use these to pressure-test the "
        "proposed API and verification strategy."
    ),
    (
        "Plan the smallest useful increment. Preserve decision gates and stopping "
        "conditions; defer abstractions, dependencies, macros, or published "
        "components until the preceding evidence justifies them."
    ),
    (
        "Where formal verification is selected, first sketch the independent "
        "model, premises, invariants, representation relationships, and principal "
        "proof obligations. Treat proposed lemmas as provisional. Defer detailed "
        "proof engineering until implementation exposes the verification "
        "conditions; do not add assumptions, admissions, or trusted proof bodies "
        "merely to make incomplete proofs pass. Unproved statements may remain in "
        "the plan until that milestone."
    ),
    (
        "Give each major milestone explicit acceptance commands, including "
        "applicable proof checks and the formatting, linting, and test gates. "
        "Keep commits coherent and useful as rollback points."
    ),
    PLAN_APPROVAL_AND_ROADMAP_BULLET,
    "## Architecture and operational boundaries",
    (
        "Keep domain policy separate from filesystem, process, network, framework, "
        "and telemetry adapters. Inject dependencies where needed through existing "
        "interfaces or narrow closures; avoid speculative layers and dependency "
        "cycles."
    ),
    (
        "Make fallibility, mutation, and side-effects explicit in APIs. Preserve "
        "I/O, parsing, and permission errors rather than silently converting them "
        "into absence, `false`, or empty success. Compose side-effects at "
        "orchestration boundaries; queries must not hide writes or unrelated "
        "workflow policy."
    ),
    (
        "For streams, subprocesses, retries, caches, queues, and background tasks, "
        "define applicable size limits, deadlines, ownership, cancellation, and "
        "cleanup. A timeout does not bound accumulated bytes. Include waiting and "
        "cleanup in the operation's budget. Define partial-failure and retry "
        "behaviour where updates span multiple effects; keep locks narrow and "
        "ordered, avoiding holds across awaits or external calls unless explicitly "
        "justified."
    ),
    (
        "Validate untrusted inputs before privileged effects, use structured APIs "
        "instead of executable string construction, and grant only required "
        "permissions."
    ),
    (
        "For each changed behaviour, identify a plausible incorrect implementation "
        "and ensure the test rejects it. Assert observable results, errors, and "
        "side-effects; mock calls or configuration text alone do not prove "
        "execution. Negative tests must establish the precondition that would "
        "expose the defect."
    ),
    (
        "Exercise the boundary that owns the promise: public API, executable, or "
        "protocol adapter. Private-helper tests complement this coverage. Fakes "
        "must support relevant failures and verify their propagation through "
        "orchestration. Test local integration contracts rather than third-party "
        "tools themselves."
    ),
    (
        "Test relevant partial failures, cancellation, shutdown, and cleanup with "
        "deterministic coordination where practical. Avoid relying solely on sleeps "
        "or exact deltas from shared global counters. Restore fixture resources even "
        "when assertions fail, and account for host capabilities and privileges."
    ),
    (
        "Select verification proportionately: named examples or `rstest` tables for "
        "finite contracts, `proptest` for broad input spaces or operation "
        "sequences, and `kani` for exhaustive exploration within explicit bounds. "
        "Use `verus` for selected lemmas or contractual invariants requiring "
        "unbounded proof over a suitable semantic model. Proofs must establish the "
        "property from appropriate premises, not restate or assume it. "
        "Straightforward integration and presentation work must not acquire "
        "artificial proof obligations. Keep executable integration and behavioural "
        "tests alongside proofs."
    ),
    (
        "Keep secrets, credentials, raw payloads, and sensitive paths out of logs, "
        "errors, traces, and snapshots. Prefer stable error categories and bounded "
        "contextual fields over arbitrary error text."
    ),
    (
        "For new operational telemetry, document and exercise the application's "
        "collection path. Verify a relevant event produces a non-zero signal "
        "through that path; helper-only assertions or comparisons of zero counters "
        "do not establish useful instrumentation."
    ),
)

COMMENTS_AND_DEFERRED_WORK_GUIDANCE = """\
## Comments and deferred work

- **Code before commentary.** Use expressive names, coherent abstractions,
  explicit domain models, and enforceable contracts in preference to explanatory
  prose. Refactor avoidable complexity rather than documenting it.
- **Document irreducible rationale.** Preserve useful explanations of external
  constraints, contractual semantics, safety obligations, mathematical
  reasoning, and substantive design decisions. Do not narrate the implementation
  or rationalize remediable deficiencies.
- **Enforce invariants.** Where a comment describes a requirement that types,
  ownership, encapsulation, validation, tests, or static analysis could enforce,
  prefer a proportionate enforcement mechanism.
- **Track deferred work locally.** Every actionable `TODO`, `FIXME`, `HACK`,
  `XXX`, or equivalent marker must reference an open issue in the repository's
  issue tracker. Reuse existing issues where applicable. Do not use comments as
  a backlog.
- **Track external blockers locally.** An external issue reference does not
  replace a local tracking issue. Record the external dependency, its impact,
  and the conditions under which the workaround can be removed.
- **Distinguish exceptions from deferred fixes.** Required diagnostic
  suppressions must carry a specific justification, not a spurious `TODO` or
  `FIXME`. Temporary suppressions must reference a local issue tracking their
  removal. Address the underlying deficiency rather than suppressing valid
  diagnostics.
- **Reconcile action markers.** When modifying affected code or upgrading
  dependencies, verify associated tracking issues. Remove obsolete markers and
  retire resolved workarounds when the supported dependency and toolchain ranges
  permit. Reconcile closed or superseded local issues against the
  implementation.
- **Respect scope.** Resolve deficiencies within the authorized scope. Record
  substantial out-of-scope findings as separate, locally tracked work;
  consolidate trivial related findings. Do not expand an unrelated change merely
  to eliminate comments.

- **Before review:** Inspect the complete diff, including tests, fixtures,
  scripts, examples, and documentation. Check file-size limits, module
  documentation, doc-comment placement, assertion diagnostics, duplicated test
  setup, and applicable spelling and formatting gates. Inspect new and modified
  comments, action markers, workarounds, and diagnostic suppressions. Confirm
  that they comply with the comments and deferred-work policy. Link relevant
  roadmap entries, issues, and the ExecPlan in the PR description.

- Use item-scoped `#[expect(lint, reason = "...")]`; blanket allowances and
  artificial references that hide unused code are forbidden. Narrow feature and
  test-support compilation boundaries instead. Delete unused helpers unless
  concrete tracked work justifies a temporary expectation. Apply the comments
  and deferred-work policy to every diagnostic suppression: give enduring
  exceptions a specific reason and link temporary exceptions to an open local
  issue. Use a narrowly scoped `#[allow(lint, reason = "...")]` only as a last
  resort when a verified toolchain or macro limitation prevents an expectation.
"""

DECISION_HISTORY_REFERENCE = (
    (
        "**Decision history:** Preserve accepted ADR decisions; record subsequent "
        "changes through the ADR amendment and supersession process in the "
        "[documentation style guide](docs/documentation-style-guide.md). Capture "
        "proof-driven API, representation, and invariant decisions in the design "
        "documentation."
    ),
)

AMENDMENT_PROCESS_GUIDANCE = (
    "### Amendment and supersession",
    (
        "An accepted ADR is a historical record of the decision made at that time. "
        "Preserve its original context, decision, and consequences; do not rewrite "
        "them to describe later behaviour."
    ),
    (
        "When an accepted ADR needs a targeted correction rather than replacement, "
        "add an `Amended by ADR-nnnn (YYYY-MM-DD)` banner to its Status section and "
        "an `## Amendments` section that preserves the original decision as history."
    ),
    (
        "For a changed decision, create a new ADR with the next sequence number and "
        "link to the decision it supersedes. Set the original ADR's status to "
        "`Superseded` and link to the new ADR. Preserve both records."
    ),
    (
        "Link the replacing ADR from every design document and index that "
        "referenced the superseded decision."
    ),
    (
        "Run the documentation and spelling gates after either change so links "
        "and terminology stay current."
    ),
)

REMOVED_HOST_TOOL_NAMES = (
    "mbake",
    "strace",
    "gdb",
    "ripgrep",
    "ltrace",
    "valgrind",
    "bpftrace",
    "lsof",
    "htop",
    "iotop",
    "ncdu",
    "tree",
    "bat",
    "delta",
    "tcpdump",
    "nmap",
    "lldb",
    "eza",
    "fzf",
    "hyperfine",
    "shellcheck",
    "fd",
    "checkmake",
    "srgn",
    "difft",
)

REMOVED_HOST_TOOL_INVENTORY = (
    "## Additional tooling",
    "The following tooling is available in this environment",
    *(f"- `{name}`" for name in REMOVED_HOST_TOOL_NAMES),
)


def _normalized(text: str) -> str:
    """Collapse whitespace so guidance matches across line wrapping."""
    return " ".join(text.split())


def _block_text(lines: list[str]) -> str:
    """Join a block's lines and drop a leading top-level bullet marker."""
    return _normalized(" ".join(lines)).removeprefix("- ")


def _guidance_blocks(document: str) -> set[str]:
    """Split Markdown into normalized heading, paragraph, and bullet blocks."""
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw_line in document.splitlines():
        line = raw_line.strip()
        if not line:
            if current:
                blocks.append(current)
                current = []
            continue
        if current and line.startswith(("#", "- ")):
            blocks.append(current)
            current = []
        current.append(line)
    if current:
        blocks.append(current)
    return {_block_text(block) for block in blocks}


def _assert_guidance_blocks(document: str, required: tuple[str, ...]) -> None:
    """Assert each required guidance block appears verbatim in the document."""
    blocks = _guidance_blocks(document)
    missing = [text for text in required if _normalized(text) not in blocks]
    assert not missing, f"rendered guidance is missing {missing!r}"


def test_guidance_blocks_reject_negated_requirement() -> None:
    """A negated roadmap requirement does not satisfy the guidance contract."""
    document = (
        "## Planning and verification\n\n"
        "- When plan approval is required, deliver the plan for review and wait for "
        "approval before implementation. Keep the active plan current, and do not "
        "mark relevant roadmap entries complete only after their acceptance "
        "criteria pass.\n"
    )

    with pytest.raises(AssertionError, match="roadmap entries"):
        _assert_guidance_blocks(document, (PLAN_APPROVAL_AND_ROADMAP_BULLET,))


def test_rendered_agents_retains_planning_and_boundary_contracts(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """Rendered contributor guidance states the planning and boundary contracts."""
    project = render_project(
        tmp_path,
        copier,
        project_name="PlanningGuidanceExample",
        package_name="planning_guidance_example",
    )
    agents = read_generated_text(project / "AGENTS.md")

    _assert_guidance_blocks(agents, PLANNING_AND_BOUNDARY_GUIDANCE)


@pytest.mark.parametrize("flavour", ("lib", "app"))
@pytest.mark.parametrize("enable_polonius", (False, True))
def test_rendered_comments_and_deferred_work_policy(
    tmp_path: Path, copier: CopierFixture, flavour: str, enable_polonius: bool
) -> None:
    """All renders retain the policy and ship no untracked scaffold work."""
    project = render_project(
        tmp_path,
        copier,
        project_name="CommentPolicyExample",
        package_name="comment_policy_example",
        flavour=flavour,
        enable_polonius=enable_polonius,
    )
    agents = read_generated_text(project / "AGENTS.md")
    _assert_guidance_blocks(
        agents, tuple(sorted(_guidance_blocks(COMMENTS_AND_DEFERRED_WORK_GUIDANCE)))
    )
    assert "Comment *why*, not *what*" not in agents, (
        "rendered guidance must not encourage explaining avoidable complexity"
    )
    developer_guide = read_generated_text(project / "docs" / "developers-guide.md")
    fixture_guide = read_generated_text(
        project / "docs" / "rust-testing-with-rstest-fixtures.md"
    )
    assert "An upstream fix being merged, released, and usable" in _normalized(
        developer_guide
    ), "developer guide must distinguish upstream and downstream resolution"
    assert "Track its removal in an open local issue" in _normalized(fixture_guide), (
        "fixture exceptions must not rely solely on upstream references"
    )
    paths = ("src/lib.rs", "src/main.rs") if flavour == "app" else ("src/lib.rs",)
    for path in paths:
        scaffold = read_generated_text(project / path)
        assert not any(
            marker in scaffold for marker in ("TODO", "FIXME", "HACK", "XXX")
        ), f"{path} must not ship untracked deferred work"
    if flavour == "app":
        main = read_generated_text(project / "src/main.rs")
        assert "Greeting is intentional command output on stdout" in main, (
            "the scaffold's stdout exception must describe intentional output"
        )


def test_rendered_agents_links_documented_adr_amendment_process(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """Decision-history guidance links an amendment process the guide documents."""
    project = render_project(
        tmp_path,
        copier,
        project_name="DecisionHistoryExample",
        package_name="decision_history_example",
    )
    agents = read_generated_text(project / "AGENTS.md")
    style_guide = read_generated_text(project / "docs" / "documentation-style-guide.md")

    _assert_guidance_blocks(agents, DECISION_HISTORY_REFERENCE)
    _assert_guidance_blocks(style_guide, AMENDMENT_PROCESS_GUIDANCE)


def test_rendered_agents_omits_host_tool_inventory(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """Rendered contributor guidance does not reinstate the host tool inventory."""
    project = render_project(
        tmp_path,
        copier,
        project_name="ToolInventoryExample",
        package_name="tool_inventory_example",
    )
    agents = _normalized(read_generated_text(project / "AGENTS.md"))

    present = [text for text in REMOVED_HOST_TOOL_INVENTORY if text in agents]
    assert not present, f"host tool inventory has returned: {present!r}"
