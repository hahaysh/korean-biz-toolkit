"""Korean public holiday engine.

Computed from the Korean statute and decree in force, with the lunar dates
converted through the Korea Astronomy and Space Science Institute (KASI)
lunar/solar table shipped by the ``korean-lunar-calendar`` package.

Legal basis
-----------
* 「공휴일에 관한 법률」 (법률 제21338호, 2026-02-10 공포, 2026-05-11 시행)
* 「관공서의 공휴일에 관한 규정」 (대통령령 제36290호, 2026-04-30 공포,
  2026-05-01 시행 / 제2조제2호는 2026-05-11 시행)
* 개정 전 조문: 대통령령 제33448호 (2023-05-04 시행)

The engine reproduces the article structure of each era, so the text of
"제2조 제N호" returned with a holiday matches the decree that was in force
on that date.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from typing import Literal

from .data import load_overlay

__all__ = [
    "SUPPORTED_END",
    "SUPPORTED_START",
    "WEEKDAY_KO",
    "Holiday",
    "HolidayRangeError",
    "holiday_map",
    "holidays_between",
    "holidays_for_year",
    "is_holiday",
    "long_weekends",
    "next_holidays",
]

#: The engine reproduces the decree as in force from 2021-08-04 (전문개정).
SUPPORTED_START = date(2021, 8, 4)
SUPPORTED_END = date(2035, 12, 31)

WEEKDAY_KO = ("월", "화", "수", "목", "금", "토", "일")

# Decree-era boundaries.
_ERA_C_START = date(2023, 5, 4)   # 부처님오신날·기독탄신일 substitute expansion
_ERA_D_START = date(2026, 5, 1)   # 노동절 added
_CONSTITUTION_START = date(2026, 5, 11)  # 제헌절 back as a public holiday


class HolidayRangeError(ValueError):
    """Raised when a date falls outside the range the engine covers."""


@dataclass(frozen=True)
class Holiday:
    """One public holiday (or substitute / election / temporary holiday)."""

    date: date
    name: str
    key: str
    kind: Literal["public", "substitute", "election", "temporary"]
    article: str
    substitutes_for: tuple[str, ...] = field(default=())
    note: str | None = None

    @property
    def weekday(self) -> int:
        return self.date.weekday()

    @property
    def weekday_ko(self) -> str:
        return WEEKDAY_KO[self.date.weekday()]

    def as_dict(self) -> dict:
        out = {
            "date": self.date.isoformat(),
            "weekday": self.weekday_ko,
            "name": self.name,
            "kind": self.kind,
            "article": self.article,
            "is_weekend": self.date.weekday() >= 5,
        }
        if self.substitutes_for:
            out["substitutes_for"] = list(self.substitutes_for)
        if self.note:
            out["note"] = self.note
        return out


# --------------------------------------------------------------------------
# Holiday definitions
# --------------------------------------------------------------------------

#: Fixed-date holidays: (key, month, day, name).
_FIXED: tuple[tuple[str, int, int, str], ...] = (
    ("new_year", 1, 1, "1월 1일"),
    ("independence", 3, 1, "3·1절"),
    ("labour", 5, 1, "노동절"),
    ("children", 5, 5, "어린이날"),
    ("memorial", 6, 6, "현충일"),
    ("constitution", 7, 17, "제헌절"),
    ("liberation", 8, 15, "광복절"),
    ("foundation", 10, 3, "개천절"),
    ("hangul", 10, 9, "한글날"),
    ("christmas", 12, 25, "기독탄신일"),
)

_NATIONAL_KEYS = frozenset(
    {"independence", "constitution", "liberation", "foundation", "hangul"}
)

#: Which subparagraph of 제2조 each holiday sits in, per decree era.
_ARTICLE_C = {
    "independence": "제2조 제2호",
    "liberation": "제2조 제2호",
    "foundation": "제2조 제2호",
    "hangul": "제2조 제2호",
    "new_year": "제2조 제3호",
    "seollal": "제2조 제4호",
    "buddha": "제2조 제6호",
    "children": "제2조 제7호",
    "memorial": "제2조 제8호",
    "chuseok": "제2조 제9호",
    "christmas": "제2조 제10호",
}
_ARTICLE_D = {
    "independence": "제2조 제2호",
    "constitution": "제2조 제2호",
    "liberation": "제2조 제2호",
    "foundation": "제2조 제2호",
    "hangul": "제2조 제2호",
    "new_year": "제2조 제3호",
    "seollal": "제2조 제4호",
    "buddha": "제2조 제5호",
    "labour": "제2조 제6호",
    "children": "제2조 제7호",
    "memorial": "제2조 제8호",
    "chuseok": "제2조 제9호",
    "christmas": "제2조 제10호",
}


@dataclass(frozen=True)
class _Era:
    start: date
    articles: dict
    #: ①1 — holiday overlaps Saturday or Sunday
    sat_sun: frozenset
    #: ①2 — lunar holiday block overlaps Sunday
    sunday: frozenset
    #: ①3 — holiday overlaps another holiday on a weekday
    overlap: frozenset
    #: holidays that exist at all in this era (by date gate below)
    holidays: frozenset


_ERA_B = _Era(
    start=SUPPORTED_START,
    articles=_ARTICLE_C,
    sat_sun=frozenset(
        {"independence", "liberation", "foundation", "hangul", "children", "christmas"}
    ),
    sunday=frozenset({"seollal", "chuseok"}),
    overlap=frozenset(
        {
            "independence",
            "liberation",
            "foundation",
            "hangul",
            "seollal",
            "children",
            "chuseok",
            "christmas",
        }
    ),
    holidays=frozenset(
        {
            "new_year",
            "independence",
            "seollal",
            "buddha",
            "children",
            "memorial",
            "chuseok",
            "liberation",
            "foundation",
            "hangul",
            "christmas",
        }
    ),
)

_ERA_C = _Era(
    start=_ERA_C_START,
    articles=_ARTICLE_C,
    sat_sun=_ERA_B.sat_sun | {"buddha"},
    sunday=_ERA_B.sunday,
    overlap=_ERA_B.overlap | {"buddha"},
    holidays=_ERA_B.holidays,
)

_ERA_D = _Era(
    start=_ERA_D_START,
    articles=_ARTICLE_D,
    sat_sun=_ERA_C.sat_sun | {"labour", "constitution"},
    sunday=_ERA_C.sunday,
    overlap=_ERA_C.overlap | {"labour", "constitution"},
    holidays=_ERA_C.holidays | {"labour", "constitution"},
)

_ERAS = (_ERA_B, _ERA_C, _ERA_D)


def _era_on(d: date) -> _Era:
    era = _ERAS[0]
    for candidate in _ERAS:
        if d >= candidate.start:
            era = candidate
    return era


# --------------------------------------------------------------------------
# Lunar conversion
# --------------------------------------------------------------------------


@lru_cache(maxsize=512)
def _lunar_to_solar(lunar_year: int, lunar_month: int, lunar_day: int) -> date:
    """Convert a lunar date to the solar (Gregorian) date, KASI table."""
    from korean_lunar_calendar import KoreanLunarCalendar

    cal = KoreanLunarCalendar()
    if not cal.setLunarDate(lunar_year, lunar_month, lunar_day, False):
        raise HolidayRangeError(
            f"lunar date out of range: {lunar_year}-{lunar_month}-{lunar_day}"
        )
    return date.fromisoformat(cal.SolarIsoFormat())


def _lunar_block(year: int, month: int, day: int, span: int = 1) -> tuple[date, ...]:
    centre = _lunar_to_solar(year, month, day)
    return tuple(centre + timedelta(days=i) for i in range(-span, span + 1))


# --------------------------------------------------------------------------
# Base holidays
# --------------------------------------------------------------------------


def _base_holidays(year: int) -> list[Holiday]:
    out: list[Holiday] = []
    for key, month, day, name in _FIXED:
        d = date(year, month, day)
        if key == "labour" and d < _ERA_D_START:
            continue
        if key == "constitution" and d < _CONSTITUTION_START:
            continue
        out.append(
            Holiday(
                date=d,
                name=name,
                key=key,
                kind="public",
                article=_era_on(d).articles[key],
            )
        )

    # 설날 연휴 (음력 12월 말일 · 1월 1일 · 1월 2일)
    new_year_day = _lunar_to_solar(year, 1, 1)
    for offset, suffix in ((-1, "설날 전날"), (0, "설날"), (1, "설날 다음 날")):
        d = new_year_day + timedelta(days=offset)
        out.append(
            Holiday(
                date=d,
                name=suffix,
                key="seollal",
                kind="public",
                article=_era_on(d).articles["seollal"],
            )
        )

    # 부처님오신날 (음력 4월 8일)
    d = _lunar_to_solar(year, 4, 8)
    out.append(
        Holiday(
            date=d,
            name="부처님오신날",
            key="buddha",
            kind="public",
            article=_era_on(d).articles["buddha"],
        )
    )

    # 추석 연휴 (음력 8월 14일 · 15일 · 16일)
    chuseok = _lunar_to_solar(year, 8, 15)
    for offset, suffix in ((-1, "추석 전날"), (0, "추석"), (1, "추석 다음 날")):
        d = chuseok + timedelta(days=offset)
        out.append(
            Holiday(
                date=d,
                name=suffix,
                key="chuseok",
                kind="public",
                article=_era_on(d).articles["chuseok"],
            )
        )
    return out


# --------------------------------------------------------------------------
# Substitute holidays (제3조)
# --------------------------------------------------------------------------


def _assign_substitutes(window: list[Holiday]) -> list[Holiday]:
    """Return substitute holidays for the given window of holidays."""
    by_date: dict[date, list[Holiday]] = {}
    for h in window:
        by_date.setdefault(h.date, []).append(h)

    occupied: set[date] = set(by_date)
    substitutes: list[Holiday] = []

    for d in sorted(by_date):
        entries = by_date[d]
        era = _era_on(d)
        weekend = d.weekday()  # 5 = Saturday, 6 = Sunday
        clause: str | None = None
        eligible = [h for h in entries if h.kind in ("public", "election", "temporary")]

        # ①1 — listed holidays that overlap Saturday or Sunday
        hits = [h for h in eligible if h.key in era.sat_sun and weekend >= 5]
        if hits:
            clause = "제3조 제1항 제1호"
        else:
            # ①2 — 설날·추석 연휴 overlapping a Sunday
            hits = [h for h in eligible if h.key in era.sunday and weekend == 6]
            if hits:
                clause = "제3조 제1항 제2호"
            else:
                # ①3 — listed holidays overlapping another public holiday on a weekday
                if weekend < 5 and len(eligible) >= 2:
                    hits = [h for h in eligible if h.key in era.overlap]
                    if hits:
                        clause = "제3조 제1항 제3호"

        if not hits or clause is None:
            continue

        # 제3조 ③: a substitute holiday that would fall on a Saturday moves on.
        # Sunday is itself a public holiday (제2조 제1호), so it is never a
        # "비공휴일" either.
        candidate = d + timedelta(days=1)
        guard = 0
        while candidate in occupied or candidate.weekday() >= 5:
            candidate += timedelta(days=1)
            guard += 1
            if guard > 60:  # pragma: no cover - defensive
                raise RuntimeError("substitute holiday search did not terminate")

        labels = {"seollal": "설날", "chuseok": "추석"}
        names = tuple(dict.fromkeys(labels.get(h.key, h.name) for h in hits))
        subs = Holiday(
            date=candidate,
            name="대체공휴일(" + "·".join(names) + ")",
            key="substitute:" + "+".join(h.key for h in hits),
            kind="substitute",
            article=clause,
            substitutes_for=names,
        )
        occupied.add(candidate)
        substitutes.append(subs)

    return substitutes


# --------------------------------------------------------------------------
# Window assembly
# --------------------------------------------------------------------------


def _overlay(year: int) -> list[Holiday]:
    return [
        Holiday(
            date=entry.date,
            name=entry.name,
            key="election" if entry.kind == "election" else "temporary",
            kind=entry.kind,  # type: ignore[arg-type]
            article=entry.article,
            note=entry.source,
        )
        for entry in load_overlay()
        if entry.date.year == year
    ]


@lru_cache(maxsize=64)
def _window(start_year: int, end_year: int) -> tuple[Holiday, ...]:
    base: list[Holiday] = []
    for year in range(start_year, end_year + 1):
        base.extend(_base_holidays(year))
        base.extend(_overlay(year))
    subs = _assign_substitutes(base)
    everything = base + subs
    everything.sort(key=lambda h: (h.date, 0 if h.kind != "substitute" else 1))
    return tuple(everything)


def _check(d: date) -> None:
    if d < SUPPORTED_START or d > SUPPORTED_END:
        raise HolidayRangeError(
            f"{d.isoformat()} is outside the supported range "
            f"({SUPPORTED_START.isoformat()} ~ {SUPPORTED_END.isoformat()}). "
            "The engine reproduces 「관공서의 공휴일에 관한 규정」 as in force "
            "from 2021-08-04; for earlier dates use an official dataset."
        )


def holidays_for_year(year: int) -> list[Holiday]:
    """All holidays whose date falls in ``year`` (including substitutes).

    For the first supported year the list starts at ``SUPPORTED_START``.
    """
    if not SUPPORTED_START.year <= year <= SUPPORTED_END.year:
        raise HolidayRangeError(
            f"{year} is outside the supported range "
            f"({SUPPORTED_START.year} ~ {SUPPORTED_END.year})"
        )
    window = _window(year - 1, year + 1)
    return [h for h in window if h.date.year == year and h.date >= SUPPORTED_START]


def holidays_between(start: date, end: date) -> list[Holiday]:
    """Holidays with ``start <= date <= end``."""
    _check(start)
    _check(end)
    if end < start:
        raise HolidayRangeError("end must not be before start")
    window = _window(start.year - 1, end.year + 1)
    return [h for h in window if start <= h.date <= end]


@lru_cache(maxsize=64)
def holiday_map(year: int) -> dict[date, tuple[Holiday, ...]]:
    """Mapping of date -> holidays for one year."""
    out: dict[date, list[Holiday]] = {}
    for h in holidays_for_year(year):
        out.setdefault(h.date, []).append(h)
    return {d: tuple(v) for d, v in out.items()}


def is_holiday(d: date) -> bool:
    """True when ``d`` is a public holiday or an official substitute/election day."""
    _check(d)
    return d in holiday_map(d.year)


def long_weekends(year: int, minimum: int = 3) -> list[dict]:
    """Runs of consecutive days off (public holidays plus Saturdays and Sundays)."""
    hmap = holiday_map(year)
    days: set[date] = set(hmap)
    cur = date(year, 1, 1)
    while cur.year == year:
        if cur.weekday() >= 5:
            days.add(cur)
        cur += timedelta(days=1)

    runs: list[dict] = []
    ordered = sorted(days)
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] - ordered[j] == timedelta(days=1):
            j += 1
        length = (ordered[j] - ordered[i]).days + 1
        if length >= minimum:
            names = []
            for d in ordered[i : j + 1]:
                for h in hmap.get(d, ()):
                    names.append(f"{d.month}/{d.day} {h.name}")
            runs.append(
                {
                    "start": ordered[i].isoformat(),
                    "end": ordered[j].isoformat(),
                    "days": length,
                    "holidays": names,
                }
            )
        i = j + 1
    return runs


def next_holidays(from_date: date, count: int = 3) -> list[Holiday]:
    """The next ``count`` holiday dates on or after ``from_date``."""
    _check(from_date)
    out: list[Holiday] = []
    seen: set[date] = set()
    for year in range(from_date.year, min(SUPPORTED_END.year, from_date.year + 2) + 1):
        for h in holidays_for_year(year):
            if h.date < from_date or h.date in seen:
                continue
            seen.add(h.date)
            out.append(h)
            if len(out) >= count:
                return out
    return out
