"""Holiday engine against officially published calendars.

Expected values come from
* 한국천문연구원 달력자료 (2024, 2025, 2027) and
* the 2026 list published after the 2026-04-30 decree amendment
  (노동절 5/1, 제헌절 7/17 back as public holidays).
"""

from __future__ import annotations

from datetime import date

import pytest

from korean_biz_toolkit.holidays import (
    SUPPORTED_END,
    SUPPORTED_START,
    HolidayRangeError,
    holidays_between,
    holidays_for_year,
    is_holiday,
    long_weekends,
    next_holidays,
)

# KASI 달력자료 (공휴일 표). 2024/2025 are the pre-generated tables that do not
# include 임시공휴일; 2026/2027 are complete except for future 임시공휴일.
OFFICIAL = {
    2024: [
        "2024-01-01", "2024-02-09", "2024-02-10", "2024-02-11", "2024-02-12",
        "2024-03-01", "2024-04-10", "2024-05-05", "2024-05-06", "2024-05-15",
        "2024-06-06", "2024-08-15", "2024-09-16", "2024-09-17", "2024-09-18",
        "2024-10-03", "2024-10-09", "2024-12-25",
    ],
    2025: [
        "2025-01-01", "2025-01-28", "2025-01-29", "2025-01-30", "2025-03-01",
        "2025-03-03", "2025-05-05", "2025-05-06", "2025-06-06", "2025-08-15",
        "2025-10-03", "2025-10-05", "2025-10-06", "2025-10-07", "2025-10-08",
        "2025-10-09", "2025-12-25",
    ],
    2026: [
        "2026-01-01", "2026-02-16", "2026-02-17", "2026-02-18", "2026-03-01",
        "2026-03-02", "2026-05-01", "2026-05-05", "2026-05-24", "2026-05-25",
        "2026-06-03", "2026-06-06", "2026-07-17", "2026-08-15", "2026-08-17",
        "2026-09-24", "2026-09-25", "2026-09-26", "2026-10-03", "2026-10-05",
        "2026-10-09", "2026-12-25",
    ],
    2027: [
        "2027-01-01", "2027-02-06", "2027-02-07", "2027-02-08", "2027-02-09",
        "2027-03-01", "2027-05-01", "2027-05-03", "2027-05-05", "2027-05-13",
        "2027-06-06", "2027-07-17", "2027-07-19", "2027-08-15", "2027-08-16",
        "2027-09-14", "2027-09-15", "2027-09-16", "2027-10-03", "2027-10-04",
        "2027-10-09", "2027-10-11", "2027-12-25", "2027-12-27",
    ],
}


def dates_of(year: int, *, include_temporary: bool = True) -> list[str]:
    return sorted(
        h.date.isoformat()
        for h in holidays_for_year(year)
        if include_temporary or h.kind not in ("temporary", "election")
    )


@pytest.mark.parametrize("year", sorted(OFFICIAL))
def test_matches_official_calendar(year: int) -> None:
    expected = set(OFFICIAL[year])
    got = set(dates_of(year))
    # 2024-10-01 and 2025-01-27 are 임시공휴일 that a pre-generated KASI table
    # cannot contain; they are legitimately extra.
    extra = got - expected
    # 임시공휴일/선거일 that a pre-generated KASI table cannot carry
    allowed_extra = {"2024-10-01", "2025-01-27", "2025-06-03"}
    assert extra <= allowed_extra, extra
    assert expected <= got


def test_2026_new_holidays_added() -> None:
    names = {h.name for h in holidays_for_year(2026)}
    assert "노동절" in names
    assert "제헌절" in names
    # they did not exist before the 2026 amendment
    assert "노동절" not in {h.name for h in holidays_for_year(2025)}
    assert "제헌절" not in {h.name for h in holidays_for_year(2025)}


def test_substitute_never_on_weekend() -> None:
    for year in range(2022, 2036):
        for h in holidays_for_year(year):
            if h.kind == "substitute":
                assert h.date.weekday() < 5, (year, h)


def test_new_year_and_memorial_never_substituted() -> None:
    # 2022-01-01 was a Saturday; 2027-06-06 a Sunday; 2028-01-01 a Saturday.
    assert not any(
        h.kind == "substitute" and "1월 1일" in h.substitutes_for
        for h in holidays_for_year(2022)
    )
    assert not any(
        h.kind == "substitute" and "현충일" in h.substitutes_for
        for h in holidays_for_year(2027)
    )
    assert not any(
        h.kind == "substitute" and "1월 1일" in h.substitutes_for
        for h in holidays_for_year(2028)
    )


def test_buddha_substitute_only_from_2023_05_04() -> None:
    # 2022-05-08 부처님오신날 was a Sunday: no substitute under the old decree.
    assert date(2022, 5, 9) not in {h.date for h in holidays_for_year(2022)}
    # 2023-05-27 was a Saturday and the expanded decree was already in force.
    subs = [h for h in holidays_for_year(2023) if h.kind == "substitute"]
    assert date(2023, 5, 29) in {h.date for h in subs}


def test_two_holidays_same_day_get_one_substitute() -> None:
    # 2025-05-05 어린이날 + 부처님오신날 → one substitute, 2025-05-06.
    subs = [h for h in holidays_for_year(2025) if h.kind == "substitute"]
    may = [h for h in subs if h.date.month == 5]
    assert [h.date for h in may] == [date(2025, 5, 6)]
    assert set(may[0].substitutes_for) == {"어린이날", "부처님오신날"}


def test_is_holiday_and_range() -> None:
    assert is_holiday(date(2027, 2, 9)) is True
    assert is_holiday(date(2027, 2, 10)) is False
    with pytest.raises(HolidayRangeError):
        is_holiday(date(2020, 1, 1))
    with pytest.raises(HolidayRangeError):
        holidays_for_year(2036)
    with pytest.raises(HolidayRangeError):
        holidays_between(date(2027, 3, 1), date(2036, 1, 1))


def test_between_matches_year_membership() -> None:
    within = holidays_between(date(2027, 1, 1), date(2027, 12, 31))
    assert within == sorted(within, key=lambda h: h.date)
    assert len(within) == len(holidays_for_year(2027))


def test_long_weekends() -> None:
    runs = long_weekends(2027)
    seollal = [r for r in runs if r["start"] == "2027-02-06"]
    assert seollal and seollal[0]["days"] == 4 and seollal[0]["end"] == "2027-02-09"


def test_next_holidays_crosses_year() -> None:
    nxt = next_holidays(date(2026, 12, 15), 2)
    assert [h.date for h in nxt] == [date(2026, 12, 25), date(2027, 1, 1)]


def test_overlay_entries() -> None:
    assert is_holiday(date(2025, 1, 27))  # 임시공휴일
    d2026 = {h.date for h in holidays_for_year(2026)}
    assert date(2026, 6, 3) in d2026  # 지방선거일
    kinds = {h.kind for h in holidays_for_year(2025)}
    assert {"public", "substitute", "temporary"} <= kinds


def test_supported_range_constants() -> None:
    assert SUPPORTED_START == date(2021, 8, 4)
    assert SUPPORTED_END == date(2035, 12, 31)
    assert dates_of(2021)[0] >= "2021-08-04"
