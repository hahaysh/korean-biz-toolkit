"""Working-day arithmetic."""

from __future__ import annotations

from datetime import date

import pytest

from korean_biz_toolkit.business_days import add_business_days, count_business_days
from korean_biz_toolkit.holidays import HolidayRangeError


def test_seven_business_days_over_new_year() -> None:
    out = add_business_days(date(2026, 12, 24), 7)
    # 12/25 성탄절, 12/26–27 weekend, 1/1 신정, 1/2–3 weekend are skipped
    assert out["result"] == "2027-01-06"
    assert out["result_weekday"] == "수"
    skipped = [row["date"] for row in out["skipped"]]
    assert "2026-12-25" in skipped and "2027-01-01" in skipped
    assert out["result_is_working_day"] is True


def test_zero_means_next_working_day() -> None:
    out = add_business_days(date(2027, 2, 6), 0)  # Saturday
    assert out["result"] == "2027-02-10"
    assert [row["reason"] for row in out["skipped"]][:2] == ["weekend", "weekend"]
    # a working day stays itself
    assert add_business_days(date(2027, 2, 10), 0)["result"] == "2027-02-10"


def test_negative_days() -> None:
    out = add_business_days(date(2027, 1, 4), -1)  # Monday back over the weekend
    assert out["result"] == "2026-12-31"


def test_count_between() -> None:
    out = count_business_days(date(2027, 2, 8), date(2027, 2, 12))
    assert out["calendar_days"] == 5
    # 2/8 설날 다음 날 and 2/9 대체공휴일 are off
    assert out["business_days_inclusive"] == 3
    assert out["business_days_between"] == 2
    assert [h["date"] for h in out["holidays"]] == ["2027-02-08", "2027-02-09"]


def test_saturday_shift_pattern() -> None:
    # 2027-03-06 is a plain Saturday: a working day under weekend="sun"
    out = add_business_days(date(2027, 3, 5), 1, weekend="sun")
    assert out["result"] == "2027-03-06"
    # ...but not under the default sat_sun pattern
    assert add_business_days(date(2027, 3, 5), 1)["result"] == "2027-03-08"


def test_holidays_can_be_ignored() -> None:
    out = add_business_days(date(2026, 12, 24), 1, count_holidays=False)
    assert out["result"] == "2026-12-25"  # 성탄절 counted as a working day
    assert out["skipped"] == []


def test_out_of_range() -> None:
    with pytest.raises(HolidayRangeError):
        add_business_days(date(2021, 1, 4), 3)
    with pytest.raises(HolidayRangeError):
        count_business_days(date(2027, 1, 1), date(2036, 1, 1))
    with pytest.raises(ValueError):
        count_business_days(date(2027, 5, 1), date(2027, 4, 1))
