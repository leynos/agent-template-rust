# ADR-004: Make Polonius support optional

## Status

Accepted. Amended 2026-12-14 (Polonius Alpha is the default from
nightly-2026-08-06); see the amendments below.

## Context

Polonius permits borrow-centric internal APIs that the stable non-lexical
lifetime analysis rejects, but its alpha analysis still requires a dated
nightly toolchain and `-Zpolonius=next`. Applications can usually accept that
binding, while reusable libraries often need wider compiler compatibility.
Cargo build flags are also replaced whenever tooling supplies `RUSTFLAGS`, so
an enabled project must preserve the Polonius flag across every such build
surface.

## Decision

An `enable_polonius` Copier choice defaults to enabled for applications and
disabled for libraries, with either default available for explicit override.
Enabled projects propagate `-Zpolonius=next` through Cargo, Make, coverage,
Continuous Integration (CI) and release builds. This consistent propagation
establishes a single, explicit toolchain contract across every supported build
surface. Enabled projects require a dated nightly toolchain, and every explicit
`RUSTFLAGS` value must remain synchronized with the configured Polonius flag.
The amendment below removes the flag once Alpha became the compiler default.

## Progress and outcome

The template now renders the option, pinned toolchain, compiler flags, policy
guidance, CI and release configuration for the selected state. Parent-template
contract and compilation tests cover enabled and disabled applications and
libraries. The implementation and its validation are complete; future generated
projects retain an explicit opt-out or opt-in as their compatibility
requirements change.

## Amendment: Polonius Alpha is the default from nightly-2026-08-06

From `nightly-2026-08-06` the Alpha analysis is the compiler default, so the
explicit `-Zpolonius=next` flag no longer selects anything on a supporting
nightly. The template therefore stops emitting the flag in Cargo, Make,
coverage, CI and release configuration, and the flag-propagation risk below no
longer applies. The `enable_polonius` choice, its documentation and its checks
remain: an enabled project must pin a nightly dated 2026-08-06 or later, and
the Copier validator rejects an earlier date. A disabled project is not forced
off the analysis on a recent nightly; its release builds still use stable
Cargo, which is the NLL gate. `-D warnings` is independent of the answer and is
present in every CI and coverage configuration. The Polonius policy document
classifies borrow-sensitive code under NLL by building it with stable Cargo,
because an omitted flag is no longer an NLL control on a recent nightly.

## Risks

- A pinned nightly can become unavailable or acquire regressions and therefore
  requires deliberate upgrades.
- A new build path that overrides `RUSTFLAGS` could silently omit Polonius
  while the flag was required. Alpha is now the default from
  `nightly-2026-08-06`, so a rendered path carries no flag to omit.
- Enabling borrow-centric APIs can make source builds fail under stable Rust or
  a nightly dated before 2026-08-06.

## Consequences

- Generated applications adopt Polonius by default; generated libraries keep
  wider compiler compatibility by default.
- Opted-in projects document their nightly requirement and pin a nightly dated
  2026-08-06 or later.
- Maintainers must treat the Copier answer and the dated channel as one
  toolchain policy when updating generated projects.

## Amendment: releases follow the selected borrow-checker mode

An earlier amendment exempted the application release workflow from the
propagation rule above: every release built on stable Cargo with empty
`RUSTFLAGS`. That exemption is withdrawn. It let a Polonius project pass every
development gate and then fail to release, because its source does not compile
without the analysis.

The release matrix now selects the same posture as the rest of the project. A
Polonius-enabled application builds on the nightly its pinned file selects,
with empty `RUSTFLAGS`; a project without Polonius builds on stable Cargo with
empty `RUSTFLAGS`, because stable Cargo cannot parse a nightly-only flag. Both
modes clear the `-Zthreads` and mold development flags, so a released artefact
carries only the flags its source needs. The parent contracts in
`tests/helpers/tooling_contracts/polonius.py` and
`tests/test_template/test_release_workflow.py` enforce both sides of this split.
