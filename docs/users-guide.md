# User Guide

This repository is a Copier template for creating Rust projects. The generated
project is intended to be usable immediately after rendering.

## Copier Prompts

The template asks for normal project identity values such as project name,
package name, licence holder, and contact email. It also asks for package
metadata used in the generated `Cargo.toml`:

- `flavour` selects `lib` or `app` and determines the generated structure and
  release metadata.
- `enable_polonius` relies on the Polonius Alpha borrow checker, which is the
  compiler default from `nightly-2026-08-06`, so no flag is involved. When it
  is enabled the pinned nightly must be dated 2026-08-06 or later, and an
  earlier `rust_nightly_date` is rejected. It defaults to enabled for
  applications, where borrow-centric internal APIs can evolve with the project,
  and disabled for libraries, which commonly need wider compiler compatibility.
  Either default can be overridden. Existing projects should follow the
  [0.2.0 migration guide](migrations/0.2.0.md) when adopting this prompt.
- `package_description` becomes `[package].description`.
- `repository_url` becomes `[package].repository` and is used by generated
  app projects for cargo-binstall release URLs.
- `homepage_url` becomes `[package].homepage`. It defaults to empty, and a value
  equal to the repository URL is also omitted, because cargo warns that a
  homepage identical to the repository is redundant.
- `package_keywords` becomes `[package].keywords`.
- `crates_io_categories` is a multiselect of crates.io category slugs,
  including subcategories such as `development-tools::testing`, capped at the
  five that crates.io allows. It becomes `[package].categories`. The choices
  are copied from the crates.io `categories.toml`; `copier.yaml` records the
  source and date. It replaces the comma-separated `package_categories` answer;
  see the [0.7.0 migration guide](migrations/0.7.0.md). Generated projects now
  record their answers in `.copier-answers.yml`, so `copier update` can work.
- `rust_nightly_date` selects the pinned nightly toolchain date. It defaults to
  the most recent Thursday in UTC, today included, which is the dated nightly
  that the generated Dependabot configuration also tracks.
- `license_year` sets the copyright year in `LICENSE`.
- `dev_target` selects the target-specific Linux linker block generated in
  `.cargo/config.toml`.

## Generated Tooling

Generated projects use Rust 2024, a pinned nightly toolchain, strict lint
settings, and documented starter code. Library projects render `src/lib.rs`.
Application projects render `src/main.rs`, `src/lib.rs`, release automation, and
`[package.metadata.binstall]` metadata for binary installation.

When Polonius is enabled, the generated project includes `docs/polonius.md` and
matching `AGENTS.md` guidance for borrow-centric APIs. No compiler flag selects
the analysis: it is the default on the pinned nightly, so the Cargo
configuration, Makefile, and workflows carry none. The application release
workflow follows the same mode: a Polonius project releases on its dated
nightly, while a project without Polonius releases on stable. Both clear the
thread and mold development flags with an empty `RUSTFLAGS`, so a released
artefact carries only the flags its source needs. Generated projects use the
LLVM code generation backend.

Generated CI and coverage workflows pass `-D warnings` through the shared
`setup-rust` action's `rustflags` input in every configuration, whatever
`enable_polonius` is; coverage steps repeat it alongside their `lld` linker
flag when they override `RUSTFLAGS`. The pinned shared-action revision must
expose this input, so dependency updates must preserve the passthrough contract.

Generated `ci.yml` cancels superseded pull-request runs. Its workflow-level
concurrency group is keyed on the workflow and the pull-request number, falling
back to the run ID, and `cancel-in-progress` applies only to `pull_request`
events. A new push to a pull request therefore cancels the run for the previous
head, while a dispatch is never cancelled while it runs. Each dispatch has a
group of its own, so a newer dispatch never replaces an older pending one.
Existing projects adopt this behaviour only by accepting the updated `ci.yml`;
see the [0.6.0 migration guide](migrations/0.6.0.md).

CodeScene coverage belongs to `main`. The generated `ci.yml` measures coverage
on pull requests for its own ratchet and never receives the CodeScene token or
contacts CodeScene. `coverage-main.yml` runs on pushes to `main` and on
dispatch, advances the ratchet baseline for `main` only, and is the only
CodeScene caller. The shared publisher contract permits no other trigger on it,
so the daily backstop lives in a separate `coverage-backstop.yml`, which
dispatches the publisher. A `Check CodeScene token availability` step (id
`codescene_token`) runs exactly
`echo "available=${{ secrets.CS_ACCESS_TOKEN != '' }}" >> "$GITHUB_OUTPUT"`;
the upload runs only when that output is `true` and `github.ref` is
`refs/heads/main`, and takes the token as its `access-token` input, so the
generated workflow binds it in no `env` of its own; the action binds that input
for its own nested steps. Until the repository has a `CS_ACCESS_TOKEN` secret
the upload skips cleanly. Publisher runs share the concurrency group
`coverage-main-${{ github.ref }}` and never cancel one another. A merge made by
the Dependabot automerge workflow's `GITHUB_TOKEN` fires no push event, so the
caller dispatches `coverage-main.yml` once it observes that the pull request
merged into `main`. The backstop workflow dispatches it daily for a merge path
that still fails to dispatch, such as auto-merge armed by the shared workflow
and completed later by GitHub. Existing projects should follow the
[0.3.0 migration guide](migrations/0.3.0.md) to adopt this shape.

For screen readers: The following flowchart shows that `enable_polonius` does
not change the base Rust flags used by setup and coverage workflows. Both paths
use `-D warnings`, and coverage adds the `lld` linker flag to it. The
application release workflow follows the selection, using the dated nightly
when Polonius is enabled and stable Cargo otherwise, with empty `RUSTFLAGS` in
both.

```mermaid
flowchart TD
  start([Workflow start])

  start --> enable_polonius

  enable_polonius{enable_polonius}
  enable_polonius -->|true| setup_rust
  enable_polonius -->|false| setup_rust

  setup_rust["Setup Rust (setup-rust)\nwith rustflags = -D warnings"]

  setup_rust --> coverage

  coverage["Test and Measure Coverage (generate-coverage)\nRUSTFLAGS includes -D warnings and -C link-arg=-fuse-ld=lld"]
```

_Figure 1: Rust flag propagation through generated setup and coverage
workflows, identical for both Polonius answers. The application-only release
workflow follows the selection: the dated nightly when Polonius is enabled, and
stable Cargo otherwise, each with empty `RUSTFLAGS`._

Development builds use the platform LLVM backend. On Linux targets,
`.cargo/config.toml` configures clang to link with `mold` so local debug builds
link quickly. Coverage generation uses `lld` instead because LLVM coverage
tools expect LLVM-compatible linker behaviour.

Generated CI installs `rust-analyzer` with `rustup component add rust-analyzer`
after the pinned toolchain is available, so editors and analysis tools use the
same compiler as the build. It installs Whitaker through the shared
`leynos/shared-actions` `install-whitaker` action rather than a project-local
cache or installer script.

The build-tool installers and checks, lint gates, Markdown formatter, test
lanes, coverage dispatch and release workflow described in this guide are new
in 0.5.0. Existing projects should follow the
[0.5.0 migration guide](migrations/0.5.0.md) to adopt them, including the new
required tools and the release dispatch model.

## Generated Contributor Guidance

Generated projects include `AGENTS.md`. It asks contributors to plan
non-trivial work around explicit behavioural contracts and milestone acceptance
criteria, to keep approval and stopping gates, and to preserve decision
history. It also states expectations for architecture and operational
boundaries, proportionate verification, behavioural testing, observability, and
documentation accuracy.

The template no longer renders a host-specific tool inventory into `AGENTS.md`.
Tool availability belongs to the execution environment rather than the
generated project, so document the tools a workflow depends on beside that
workflow. Existing projects should follow the
[0.4.0 migration guide](migrations/0.4.0.md) when adopting this guidance.

## Validation and Environment Policy

Generated manifests deny `unknown_lints`, `renamed_and_removed_lints`,
`unsafe_code`, and `missing_docs`. Rustdoc denies `missing_crate_level_docs`,
`broken_intra_doc_links`, `private_intra_doc_links`, `bare_urls`,
`invalid_html_tags`, `invalid_codeblock_attributes`, and `unescaped_backticks`.
Clippy denies `missing_assert_message` and uses `disallowed_methods` to reject
direct calls to process-environment readers, iterators, and mutation functions.
Warnings are validation failures; these policies are not advisory.

Code that depends on environment variables must receive `mockable::Env` (or a
narrow equivalent closure) as a dependency. The production composition root
constructs `mockable::DefaultEnv`, while tests use `mockable::MockEnv`.
In-process tests must not mutate the process environment or serialize mutation
behind `Mutex`, `OnceLock`, or `serial_test`. The only mutation exception is an
end-to-end test using `assert_cmd`: `Command::env` and `Command::env_clear`
configure the isolated child process, not the test harness.

`make lint` builds documentation with Rustdoc warnings denied before running
Clippy and Whitaker. `make test` exports warning-denial flags to the selected
test runner and separately runs all-feature workspace doctests with Rustdoc
warnings denied. A warning from normal tests, the documentation build, or a
doctest therefore fails the command.

### Migrate an Existing Generated Project

1. Copy the current `[lints.clippy]`, `[lints.rust]`, and `[lints.rustdoc]`
   policy into each package manifest, or opt every workspace member into
   equivalent workspace lints.
2. Add the current `disallowed-methods` entries to the workspace-root
   `clippy.toml`.
3. Update the generated Makefile so `make lint` passes mandatory
   `RUSTDOCFLAGS` to `cargo doc` and `make test` passes them to workspace
   doctests. Preserve mandatory flags when appending inherited flags.
4. Declare the current `mockable` dependency, refactor direct `std::env` reads
   behind an injected `mockable::Env`, and replace in-process environment
   mutation with `mockable::MockEnv`. Wire the environment adapter at the
   composition root and construct `mockable::DefaultEnv` only in production.
5. Update contributor guidance in `AGENTS.md` to document the injection
   boundary and the `assert_cmd` child-process exception.
6. Add diagnostic messages to assertions and crate/module/public-item
   documentation where the denied lints require it.
7. Run `make check-fmt`, `make lint`, `make typecheck`, and `make test`. Fix
   every warning rather than suppressing or downgrading it.

## Makefile Targets

The generated `Makefile` exposes these public targets:

- `make all` runs formatting checks, linting, tests, the compile-time contract
  lane, and workflow contracts, then runs spelling last, after those
  prerequisites.
- `make check-fmt` verifies Rust formatting and Markdown table formatting.
- `make fmt` formats Rust and Markdown sources.
- `make lint` runs the strict YAML, GitHub Actions, and shell gates, then
  builds documentation and runs Clippy and Whitaker, with every warning denied.
- `make lint-yaml` checks every tracked YAML file with strict yamllint.
- `make lint-actions` runs actionlint, including shellcheck, over rendered
  workflows.
- `make lint-shell` runs shellcheck over tracked scripts.
- Generated projects carry `.github/actionlint.yaml`, which declares the
  `ubicloud-*` self-hosted runner labels.
- `make typecheck` type-checks the workspace without building.
- `make test` runs `cargo nextest run` when cargo-nextest is installed and
  falls back to `cargo test` otherwise. It denies warnings in normal tests and
  in the separate all-feature workspace doctest run. `.config/nextest.toml`
  bounds each test and the whole run, and serializes compiler-spawning tests.
- `make test-ui` runs compile-time contract targets named `tests/compile_*.rs`,
  or reports an intentional no-op when there are none. It runs
  `make test-ui-warmup` first, so a cold nested build is never timed.
- `make test-workflow-contracts` runs the pinned shared CV-005 checker over the
  repository, using the selection in `.github/cv005.toml`.
- `make install-build-tools` installs the pinned `mold` release, verified
  against `tools/mold/SHA256SUMS`, and the pinned nightly toolchain.
- `make check-build-tools`, `make check-rust-toolchain`, and
  `make check-coverage-tools` report missing tools and never install anything.
- `make build` builds the debug target.
- `make release` builds the release target.
- `make coverage` writes `lcov.info` using `cargo llvm-cov` and `lld`.
- `make audit` derives the Rust workspace root with `cargo metadata` and runs
  `cargo audit` once from that root. Generated CI skips this gate for
  Dependabot pull requests so whole-lockfile advisories do not block unrelated
  dependency bumps; human pull requests still run it. The separate
  `.github/workflows/audit.yml` workflow runs weekly and can also be triggered
  manually to keep the lockfile covered.
- `make markdownlint` checks Markdown files and enforces en-GB-oxendict
  spelling.
- `make spelling` runs the shared `typos-config-builder` gate. It regenerates
  `typos.toml` from the live shared dictionary and the `typos.local.toml`
  overlay, then checks Markdown prose, so `typos.toml` is never drift checked
  in CI. The gate enumerates its inputs with `git ls-files`, so the project
  must be a Git repository with its files staged; `make spelling` fails with
  that instruction when it is not. The first run writes `typos.toml`, which is
  generated but tracked output: commit it alongside the rest of the project.
- `make nixie` validates Mermaid diagrams.

Install `clang`, `lld`, `mold`, `python3`, and `cargo-audit` before running the
full generated workflow locally on Linux.

## Dependency Updates

Generated projects configure `.github/dependabot.yml` to check GitHub Actions
and Cargo dependencies daily, and the pinned `rust-toolchain` file weekly on
Thursday at 09:00 UTC, once the Thursday-dated nightly is published. It groups
shared-action callers into one pull request, routine GitHub Action minor and
patch updates into another, and Cargo and toolchain minor and patch updates
into further pull requests; a Cargo major update stays on its own pull request.
Fresh action and Cargo releases cool down for seven days and Cargo major
updates for fourteen, so a withdrawn or broken release is not adopted
immediately. The toolchain entry has no cooldown, because its weekly schedule
already makes one redundant. No `labels` list is configured, so Dependabot
applies its default `dependencies` and ecosystem labels.

## Delayed Pull Request Comment

Generated projects include `.github/workflows/delayed-pr-comment.yml`, which
posts one comment on a pull request after a requested delay. It runs only on
manual dispatch and takes three inputs: `pr_number`, the pull request to
comment on; `delay_minutes`, a whole number of minutes capped at 345; and
`message`, the comment body.

The job calls the shared reusable workflow in `leynos/shared-actions`, pinned
to a full commit SHA, and asks for only `pull-requests: write`. That workflow
validates both numbers as digits only, caps the delay at 345 minutes, bounds
the job just under GitHub's 360-minute limit so a valid delay is never
cancelled, and posts the comment verbatim with `gh`. Every input is untrusted,
so each one reaches the shell only through the environment, never through an
expression in a script.

## Scheduled Mutation Testing

Generated projects include `.github/workflows/mutation-testing.yml`, a
scheduled GitHub Actions workflow that runs mutation testing with
`cargo-mutants`. It is a thin caller of the shared `leynos/shared-actions`
`mutation-cargo` reusable workflow.

Mutation testing measures test-suite quality. It introduces small changes
(mutants) into the source and confirms the tests fail in response. A surviving
mutant marks a code path the tests do not meaningfully exercise, so promote it
into a new test rather than ignoring it.

The workflow runs on a daily schedule (09:15 UTC by default) and can also be
started manually from the **Actions** tab with **Run workflow**. Scheduled runs
mutate only files changed within the detection window, so routine runs stay
fast; a manual dispatch mutates the whole crate, fanned out across shards.
Because the runs are scheduled rather than gating pull requests, they surface
coverage gaps without slowing day-to-day CI, and they do not block merges.

When adopting the workflow in a new repository, stagger the cron slot: pick an
unclaimed daily time to avoid concurrent runs across related repositories. The
`mutation` job runs with a least-privilege token (`contents: read` plus
`id-token: write` for workflow-source resolution).

Results land in the run's job summary: a final job posts per-target outcome
counts and a table of surviving mutants, and each shard uploads its
`mutants.out/` directory as a `mutation-report-*` artefact. When nothing
relevant changed, the run writes a skip message and finishes in seconds.
Surviving mutants and timeouts are informational and leave the run green, so a
red run means something actually broke — a usage error, an already-failing test
baseline, or an internal error. Watch for those through GitHub's notifications
for failed scheduled runs.
