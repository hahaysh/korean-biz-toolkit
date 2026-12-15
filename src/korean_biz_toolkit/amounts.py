"""Korean amount formatting and parsing (계약서·세금계산서 금액 표기)."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

__all__ = ["AmountError", "format_amount", "parse_amount"]

MAX_AMOUNT = 10**20 - 1  # 9999경

#: 4-digit group units used when reading a number out loud.
_GROUP_UNITS: tuple[tuple[int, str], ...] = (
    (10**16, "경"),
    (10**12, "조"),
    (10**8, "억"),
    (10**4, "만"),
)

_SMALL = ((1000, "천"), (100, "백"), (10, "십"), (1, ""))

_KOREAN_DIGITS = {
    "영": "0",
    "공": "0",
    "일": "1",
    "이": "2",
    "삼": "3",
    "사": "4",
    "오": "5",
    "육": "6",
    "칠": "7",
    "팔": "8",
    "구": "9",
    "한": "1",
    "두": "2",
}

_LARGE_FACTORS = {"조": 10**12, "억": 10**8, "만": 10**4}
_SMALL_FACTORS = {"천": 1000, "백": 100, "십": 10}


class AmountError(ValueError):
    """Raised when an amount cannot be interpreted."""


def _read_group(value: int, *, formal: bool) -> str:
    """Read a 1..9999 group, e.g. 1234 -> '천이백삼십사'."""
    if value == 0:
        return ""
    parts: list[str] = []
    rest = value
    for factor, unit in _SMALL:
        if rest >= factor:
            digit, rest = divmod(rest, factor)
            parts.append(_digit_ko(digit, allow_one=formal or factor == 1))
            parts.append(unit)
    return "".join(parts)


def _digit_ko(digit: int, *, allow_one: bool) -> str:
    names = ("영", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구")
    if digit == 1 and not allow_one:
        return ""
    return names[digit]


def _korean_words(amount: int, *, formal: bool) -> str:
    if amount == 0:
        return "영"
    negative = amount < 0
    amount = abs(amount)
    parts: list[str] = []
    rest = amount
    for factor, unit in _GROUP_UNITS:
        if rest >= factor:
            group, rest = divmod(rest, factor)
            leading = not parts
            # 10,000 reads "만" (not "일만") in front; 1억 reads "일억".
            omit_one = (not formal) and group == 1 and unit == "만" and leading
            parts.append(("" if omit_one else _read_group(group, formal=formal)) + unit)
    if rest:
        parts.append(_read_group(rest, formal=formal))
    text = "".join(parts)
    return ("-" if negative else "") + text


def _compact(amount: int) -> str:
    if amount == 0:
        return "0원"
    negative = amount < 0
    amount = abs(amount)
    parts: list[str] = []
    rest = amount
    for factor, unit in _GROUP_UNITS:
        if rest >= factor:
            group, rest = divmod(rest, factor)
            parts.append(f"{group:,}{unit}")
    if rest:
        parts.append(f"{rest:,}원")
    elif parts:
        parts[-1] = parts[-1] + "원"
    return ("-" if negative else "") + " ".join(parts)


def format_amount(amount: int) -> dict:
    """Render an integer KRW amount in the ways Korean documents use it."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise AmountError("amount must be an integer number of KRW (no decimals)")
    if abs(amount) > MAX_AMOUNT:
        raise AmountError(f"amount must be within ±{MAX_AMOUNT:,} KRW (9999경)")

    units: dict[str, int] = {}
    rest = abs(amount)
    for factor, unit in _GROUP_UNITS:
        group, rest = divmod(rest, factor)
        units[unit] = group
    units["원"] = rest

    words = _korean_words(amount, formal=False)
    formal_words = _korean_words(abs(amount), formal=True)
    prefix = "마이너스 일금 " if amount < 0 else "일금 "
    return {
        "amount": amount,
        "digits": f"{amount:,}",
        "korean": words,
        "korean_check": f"{prefix}{formal_words}원정",
        "compact": _compact(amount),
        "units": units,
        "is_negative": amount < 0,
    }


def _normalize(text: str) -> str:
    if not isinstance(text, str):
        raise AmountError("text must be a string")
    s = text.strip()
    if not s:
        raise AmountError("text is empty")
    # honour markers and currency words
    s = re.sub(r"(일금|금액|합계|총액|금)", "", s)
    s = re.sub(r"(원정|원화|정|짜리)", "", s)
    s = s.replace("원", "")
    s = s.replace(",", "").replace("_", "").replace(" ", "").replace("\u00a0", "")
    s = s.replace("약", "").replace("정도", "")
    s = re.sub(r"[₩$]", "", s)
    s = re.sub(r"(KRW|krw)", "", s)
    for ko, digit in _KOREAN_DIGITS.items():
        s = s.replace(ko, digit)
    return s


_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)?([조억만천백십])?")


def parse_amount(text: str) -> dict:
    """Read a Korean amount string such as '1억 2,345만원' or '일금 삼천만 원정'."""
    s = _normalize(text)
    if not s:
        raise AmountError(f"no amount found in {text!r}")

    total = Decimal(0)
    section = Decimal(0)
    pos = 0
    tokens = 0
    while pos < len(s):
        match = _TOKEN_RE.match(s, pos)
        if not match or match.end() == pos:
            raise AmountError(
                f"cannot read {s[pos:]!r} in {text!r}; expected digits, Korean numerals "
                "or units 천/백/십/만/억/조"
            )
        number_text, unit = match.groups()
        pos = match.end()
        if number_text is None and unit is None:
            raise AmountError(f"cannot read {text!r}")
        try:
            number = Decimal(number_text) if number_text is not None else None
        except InvalidOperation as exc:  # pragma: no cover - regex guards this
            raise AmountError(f"bad number {number_text!r}") from exc
        tokens += 1
        if unit in _SMALL_FACTORS:
            # "십만" — an implicit 1 before a small unit
            section += (number if number is not None else Decimal(1)) * _SMALL_FACTORS[unit]
        elif unit in _LARGE_FACTORS:
            # "2천3백만" — the many-unit applies to the section; only a bare
            # unit at the start means 1 ("만" = 10,000)
            if number is not None:
                section += number
            elif section == 0:
                section = Decimal(1)
            total += section * _LARGE_FACTORS[unit]
            section = Decimal(0)
        elif unit is None:
            section += number if number is not None else Decimal(1)
        else:  # pragma: no cover - regex restricts units
            raise AmountError(f"unknown unit {unit!r}")
    total += section

    if total != total.to_integral_value():
        raise AmountError(
            f"{text!r} is not a whole number of KRW ({total}); Korean won amounts are integers"
        )
    value = int(total)
    return {
        "amount": value,
        "digits": f"{value:,}",
        "interpreted_as": _compact(value),
        "korean": _korean_words(value, formal=False),
        "tokens": tokens,
        "input": text,
    }
