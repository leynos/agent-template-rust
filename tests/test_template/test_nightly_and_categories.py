"""Tests for the nightly default, the Polonius date gate, and the categories.

The nightly default is the most recent Thursday in UTC, today included, and
Polonius Alpha is the default only from ``nightly-2026-08-06``. The category
answer is a Copier multiselect capped at five crates.io slugs, and a legacy
comma-separated answer must carry over on update. Clock-dependent tests freeze
the in-process Copier render with ``freezegun`` and vary the local zone offset,
because the default is computed from Copier's local-time ``strftime`` filter.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
import yaml
from freezegun import freeze_time
from pytest_copier.plugin import CopierFixture

from tests.helpers.generated_files import parse_toml_file
from tests.helpers.rendering import APP, LIB, render_project

POLONIUS_DEFAULT_NIGHTLY = "2026-08-06"


def _channel(project: Path) -> str:
    """Return the rendered project's pinned toolchain channel."""
    toolchain = parse_toml_file(project / "rust-toolchain.toml")
    return str(toolchain["toolchain"]["channel"])


def _render_at(
    tmp_path: Path, copier: CopierFixture, instant: str, *, tz_offset: int = 0
) -> str:
    """Render with the default nightly under a frozen clock; return its channel.

    ``instant`` is the frozen UTC time and ``tz_offset`` the local zone's offset
    from it in hours, so Copier's local-time ``strftime`` sees a different date.
    """
    with freeze_time(instant, tz_offset=tz_offset):
        project = copier.copy(
            tmp_path,
            project_name="FrozenClock",
            package_name="frozen_clock",
            crates_io_categories=["development-tools"],
        )
    return _channel(project.path)


@pytest.mark.parametrize(
    ("instant", "tz_offset", "expected"),
    [
        # 2026-12-10 is a Thursday: today is the most recent Thursday.
        ("2026-12-10 00:00:01", 0, "nightly-2026-12-10"),
        ("2026-12-10 23:59:59", 0, "nightly-2026-12-10"),
        # A Wednesday resolves to the Thursday before it.
        ("2026-12-09 12:00:00", 0, "nightly-2026-12-03"),
        # Friday through Tuesday resolve to the same Thursday.
        ("2026-12-11 08:00:00", 0, "nightly-2026-12-10"),
        ("2026-12-15 08:00:00", 0, "nightly-2026-12-10"),
        # The week, month and year boundaries.
        ("2027-01-01 00:00:00", 0, "nightly-2026-12-31"),
        ("2028-03-01 00:00:00", 0, "nightly-2028-02-24"),
        # The instant is UTC and the local zone is offset from it. At UTC-5 the
        # local clock still reads Wednesday 21:00, but UTC is already Thursday.
        ("2026-12-10 02:00:00", -5, "nightly-2026-12-10"),
        # At UTC+14 the local clock reads Thursday 10:00, but UTC is Wednesday.
        ("2026-12-09 20:00:00", 14, "nightly-2026-12-03"),
    ],
)
def test_nightly_default_is_the_most_recent_utc_thursday(
    tmp_path: Path,
    copier: CopierFixture,
    instant: str,
    tz_offset: int,
    expected: str,
) -> None:
    """The default nightly is the latest Thursday on or before today, in UTC."""
    assert _render_at(tmp_path, copier, instant, tz_offset=tz_offset) == expected


@pytest.mark.parametrize("tz_offset", [0, -5, 14])
def test_nightly_default_is_always_a_thursday_not_after_today(
    tmp_path: Path, copier: CopierFixture, tz_offset: int
) -> None:
    """Across a run of days the default is a Thursday within six days of UTC today."""
    for day in range(1, 15):
        instant = dt.datetime(2026, 12, day, 9, 30, 0, tzinfo=dt.UTC)
        channel = _render_at(
            tmp_path / f"d{day}",
            copier,
            instant.replace(tzinfo=None).isoformat(),
            tz_offset=tz_offset,
        )
        date = dt.date.fromisoformat(channel.removeprefix("nightly-"))
        utc_today = instant.date()
        assert date.weekday() == 3, f"expected a Thursday, got {date}"
        assert 0 <= (utc_today - date).days <= 6, (utc_today, date)


def test_explicit_nightly_date_overrides_the_default(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """A supplied date wins over the computed Thursday."""
    project = render_project(
        tmp_path,
        copier,
        project_name="ExplicitNightly",
        package_name="explicit_nightly",
        rust_nightly_date="2026-09-02",
    )
    assert _channel(project.path) == "nightly-2026-09-02"


@pytest.mark.parametrize("flavour", [APP, LIB])
def test_polonius_rejects_a_nightly_before_the_alpha_default(
    tmp_path: Path, copier: CopierFixture, flavour: str
) -> None:
    """With Polonius enabled a nightly before 2026-08-06 is refused."""
    with pytest.raises(ValueError, match=POLONIUS_DEFAULT_NIGHTLY):
        copier.copy(
            tmp_path,
            project_name="OldNightly",
            package_name="old_nightly",
            flavour=flavour,
            enable_polonius=True,
            rust_nightly_date="2026-08-05",
            crates_io_categories=["development-tools"],
        )


def test_polonius_accepts_the_alpha_default_nightly_exactly(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """The first nightly with Alpha as the default is accepted."""
    project = render_project(
        tmp_path,
        copier,
        project_name="AlphaNightly",
        package_name="alpha_nightly",
        enable_polonius=True,
        rust_nightly_date=POLONIUS_DEFAULT_NIGHTLY,
    )
    assert _channel(project.path) == f"nightly-{POLONIUS_DEFAULT_NIGHTLY}"


def test_disabled_polonius_accepts_an_old_nightly(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """The date gate applies only when Polonius is enabled."""
    project = render_project(
        tmp_path,
        copier,
        project_name="OldNightlyOff",
        package_name="old_nightly_off",
        enable_polonius=False,
        rust_nightly_date="2025-06-10",
    )
    assert _channel(project.path) == "nightly-2025-06-10"


def _categories(project: Path) -> list[str]:
    """Return the rendered manifest's categories."""
    manifest = parse_toml_file(project / "Cargo.toml")
    return list(manifest["package"]["categories"])


def test_categories_render_as_a_toml_list(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """A multiselect answer, including a subcategory, renders as a TOML array."""
    project = render_project(
        tmp_path,
        copier,
        project_name="Categories",
        package_name="categories",
        crates_io_categories=[
            "command-line-utilities",
            "development-tools::testing",
        ],
    )
    assert _categories(project.path) == [
        "command-line-utilities",
        "development-tools::testing",
    ]


def test_categories_default_to_development_tools(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """Omitting the answer keeps the long-standing default category."""
    project = copier.copy(
        tmp_path, project_name="DefaultCategory", package_name="default_category"
    )
    assert _categories(project.path) == ["development-tools"]


def test_categories_accept_five_and_reject_six(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """crates.io allows five categories; the sixth is refused."""
    five = [
        "algorithms",
        "asynchronous",
        "command-line-utilities",
        "concurrency",
        "development-tools::testing",
    ]
    project = render_project(
        tmp_path / "five",
        copier,
        project_name="FiveCategories",
        package_name="five_categories",
        crates_io_categories=five,
    )
    assert _categories(project.path) == five

    with pytest.raises(ValueError, match="at most five"):
        copier.copy(
            tmp_path / "six",
            project_name="SixCategories",
            package_name="six_categories",
            crates_io_categories=[*five, "cryptography"],
        )


def test_categories_reject_an_unknown_slug(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """A slug that crates.io does not define is not an available choice."""
    with pytest.raises(ValueError, match="crates_io_categories"):
        copier.copy(
            tmp_path,
            project_name="BadCategory",
            package_name="bad_category",
            crates_io_categories=["not-a-category"],
        )


def _manifest(project: Path) -> dict[str, object]:
    """Return the rendered manifest's `[package]` table."""
    manifest = parse_toml_file(project / "Cargo.toml")
    return dict(manifest["package"])


@pytest.mark.parametrize(
    ("answers", "expect_homepage"),
    [
        ({}, False),
        ({"homepage_url": "https://github.com/example/homepage_case"}, False),
        ({"homepage_url": "https://example.com/homepage_case"}, True),
    ],
    ids=["default", "same-as-repository", "different"],
)
def test_homepage_is_set_only_when_it_differs_from_the_repository(
    tmp_path: Path,
    copier: CopierFixture,
    answers: dict[str, str],
    expect_homepage: bool,
) -> None:
    """Cargo warns on a redundant homepage, so the template never renders one."""
    project = copier.copy(
        tmp_path,
        project_name="HomepageCase",
        package_name="homepage_case",
        repository_url="https://github.com/example/homepage_case",
        **answers,
    )
    assert ("homepage" in _manifest(project.path)) is expect_homepage


def test_rendered_project_records_the_copier_answers(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """The answers file exists and holds the answers, so `copier update` works."""
    project = copier.copy(
        tmp_path,
        project_name="AnswersCase",
        package_name="answers_case",
        crates_io_categories=["development-tools::testing"],
    )
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text("utf-8"))
    assert answers["package_name"] == "answers_case"
    assert answers["crates_io_categories"] == ["development-tools::testing"]
    assert "_src_path" in answers


def test_legacy_comma_separated_answer_carries_over(
    tmp_path: Path, copier: CopierFixture
) -> None:
    """A stored legacy `package_categories` answer seeds the new default."""
    project = copier.copy(
        tmp_path,
        project_name="LegacyCategories",
        package_name="legacy_categories",
        package_categories="command-line-utilities, development-tools",
    )
    assert _categories(project.path) == [
        "command-line-utilities",
        "development-tools",
    ]
