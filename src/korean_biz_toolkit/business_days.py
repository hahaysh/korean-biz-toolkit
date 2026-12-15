"""Working-day arithmetic on the Korean public-holiday calendar."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from .holidays import (
    SUPPORTED_END,
    SUPPORTED_START,
    HolidayRangeError,
    holiday_map,
    holidays_between,
    is_holiday,
)

__all__ = ["WeekendPattern", "add_business_days", "count_business_days", "is_working_day"]

WeekendPattern = Literal["sat_sun", "sun", "none"]

_WEEKDAY_KO = "월화수목금토일"


def _weekend_set(pattern: WeekendPattern) -> frozenset[int]:
    if pattern == "sat_sun":
        return frozenset({5, 6})
    if pattern == "sun":
        return frozenset({6})
    if pattern == "none":
        return frozenset()
    raise ValueError(f"unknown weekend pattern: {pattern!r}")


def _check_range(d: date) -> None:
    if d < SUPPORTED_START or d > SUPPORTED_END:
        raise HolidayRangeError(
            f"{d.isoformat()} is outside the supported range "
            f"({SUPPORTED_START.isoformat()} ~ {SUPPORTED_END.isoformat()})"
        )


def is_working_day(
    d: date,
    weekend: WeekendPattern = "sat_sun",
    count_holidays: bool = True,
) -> bool:
    """True when ``d`` is a working day under the given weekend/holiday policy."""
    _check_range(d)
    return not (d.weekday() in _weekend_set(weekend) or (count_holidays and is_holiday(d)))


def _blocked_reason(d: date, weekend: WeekendPattern) -> dict:
    entry: dict = {
        "date": d.isoformat(),
        "weekday": _WEEKDAY_KO[d.weekday()],
    }
    if d.weekday() in _weekend_set(weekend):
        entry["reason"] = "weekend"
    else:
        names = [h.name for h in holiday_map(d.year).get(d, ())]
        entry["reason"] = "public_holiday"
        entry["holiday"] = ", ".join(names) if names else None
    return entry


def add_business_days(
    start: date,
    days: int,
    weekend: WeekendPattern = "sat_sun",
    count_holidays: bool = True,
) -> dict:
    """Move ``days`` working days from ``start``.

    ``days=0`` returns ``start`` itself when it is a working day, otherwise the
    next working day (the usual "first working day on or after" rule).
    Negative values move backwards.
    """
    _check_range(start)
    d = start
    skipped: list[dict] = []

    if days == 0:
        while not is_working_day(d, weekend, count_holidays):
            skipped.append(_blocked_reason(d, weekend))
            d += timedelta(days=1)
            _check_range(d)
        remaining = 0
    else:
        step = 1 if days > 0 else -1
        remaining = abs(days)
        while remaining > 0:
            d += timedelta(days=step)
            _check_range(d)
            if is_working_day(d, weekend, count_holidays):
                remaining -= 1
            else:
                skipped.append(_blocked_reason(d, weekend))

    return {
        "start": start.isoformat(),
        "business_days": days,
        "result": d.isoformat(),
        "result_weekday": _WEEKDAY_KO[d.weekday()],
        "result_is_working_day": is_working_day(d, weekend, count_holidays),
        "skipped": skipped,
        "weekend": weekend,
        "count_holidays": count_holidays,
    }


def count_business_days(
    start: date,
    end: date,
    weekend: WeekendPattern = "sat_sun",
    count_holidays: bool = True,
) -> dict:
    """Count working days between two dates (both inclusive)."""
    _check_range(start)
    _check_range(end)
    if end < start:
        raise ValueError("end must not be before start")

    inclusive = 0
    total = 0
    d = start
    while d <= end:
        total += 1
        if is_working_day(d, weekend, count_holidays):
            inclusive += 1
        d += timedelta(days=1)

    holidays = holidays_between(start, end) if count_holidays else []
    end_is_working = is_working_day(end, weekend, count_holidays)
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "calendar_days": total,
        "business_days_inclusive": inclusive,
        "business_days_between": inclusive - (1 if end_is_working else 0),
        "end_is_working_day": end_is_working,
        "holidays": [h.as_dict() for h in holidays],
        "weekend": weekend,
        "count_holidays": count_holidays,
    }
