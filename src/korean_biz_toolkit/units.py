"""Korean traditional and metric unit conversion (평·근·되·자 등)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

__all__ = ["UNITS", "UnitError", "convert_unit", "list_units"]

UnitKind = Literal["area", "mass", "volume", "length"]


class UnitError(ValueError):
    """Raised for unknown units or missing arguments."""


@dataclass(frozen=True)
class Unit:
    symbol: str
    name: str
    kind: UnitKind
    factor: float  # value in the kind's SI base unit (m², g, L, m)
    korean: str
    note: str | None = None


# Base units per kind: area = m², mass = g, volume = L, length = m.
UNITS: dict[str, Unit] = {}


def _add(*units: Unit) -> None:
    for unit in units:
        UNITS[unit.symbol] = unit


_add(
    # area
    Unit("m2", "제곱미터", "area", 1.0, "㎡"),
    Unit("pyeong", "평", "area", 400 / 121, "평", "1평 = 400/121㎡ (3.305785㎡). 비법정단위지만 부동산 관행"),
    Unit("jeongbo", "정보", "area", 3000 * 400 / 121, "정보", "1정보 = 3,000평"),
    Unit("danbo", "단보", "area", 300 * 400 / 121, "단보", "1단보 = 300평"),
    # mass
    Unit("g", "그램", "mass", 1.0, "g"),
    Unit("kg", "킬로그램", "mass", 1000.0, "kg"),
    Unit("geun", "근", "mass", 600.0, "근", "고기·채소 1근 = 600g 관행. 과일 일부는 400g 관행이 있어 품목 확인 필요"),
    Unit("gwan", "관", "mass", 3750.0, "관", "1관 = 3.75kg (한국 도량형)"),
    Unit("don", "돈", "mass", 3.75, "돈", "금 1돈 = 3.75g"),
    Unit("nyang", "냥", "mass", 37.5, "냥", "1냥 = 10돈 = 37.5g"),
    # volume
    Unit("L", "리터", "volume", 1.0, "L"),
    Unit("mL", "밀리리터", "volume", 0.001, "mL"),
    Unit("doe", "되", "volume", 1.8, "되", "곡물 1되 = 1.8L (미터법 환산 관행)"),
    Unit("mal", "말", "volume", 18.0, "말", "1말 = 10되 = 18L"),
    Unit("hop", "홉", "volume", 0.18, "홉", "1홉 = 1/10되 = 0.18L"),
    # length
    Unit("m", "미터", "length", 1.0, "m"),
    Unit("cm", "센티미터", "length", 0.01, "cm"),
    Unit("km", "킬로미터", "length", 1000.0, "km"),
    Unit("ja", "자(척)", "length", 10 / 33, "자", "1자 = 10/33m = 30.303cm (한국 도량형)"),
    Unit("inch", "인치", "length", 0.0254, "in"),
    Unit("ft", "피트", "length", 0.3048, "ft"),
    Unit("yd", "야드", "length", 0.9144, "yd"),
    Unit("mile", "마일", "length", 1609.344, "mi"),
)

_ALIASES = {
    "㎡": "m2",
    "m²": "m2",
    "제곱미터": "m2",
    "평방미터": "m2",
    "PY": "pyeong",
    "py": "pyeong",
    "평": "pyeong",
    "정보": "jeongbo",
    "단보": "danbo",
    "그램": "g",
    "킬로그램": "kg",
    "킬로": "kg",
    "근": "geun",
    "관": "gwan",
    "돈": "don",
    "냥": "nyang",
    "리터": "L",
    "l": "L",
    "되": "doe",
    "말": "mal",
    "홉": "hop",
    "미터": "m",
    "센티미터": "cm",
    "킬로미터": "km",
    "자": "ja",
    "척": "ja",
    "인치": "inch",
    "피트": "ft",
    "야드": "yd",
}


def _resolve(symbol: str) -> Unit:
    key = symbol.strip()
    if key in UNITS:
        return UNITS[key]
    if key in _ALIASES:
        return UNITS[_ALIASES[key]]
    lowered = key.lower()
    for alias, target in _ALIASES.items():
        if alias.lower() == lowered:
            return UNITS[target]
    raise UnitError(
        f"unknown unit {symbol!r}. Available: " + ", ".join(sorted(UNITS))
    )


def list_units(kind: UnitKind | None = None) -> dict:
    """List supported units, optionally for one kind."""
    items = [u for u in UNITS.values() if kind is None or u.kind == kind]
    return {
        "units": [
            {
                "symbol": u.symbol,
                "name": u.name,
                "korean": u.korean,
                "kind": u.kind,
                "per_base": u.factor,
                "note": u.note,
            }
            for u in sorted(items, key=lambda u: (u.kind, -u.factor))
        ]
    }


def convert_unit(value: float, from_unit: str, to_unit: str | None = None) -> dict:
    """Convert ``value`` between Korean/metric units.

    Without ``to_unit`` the value is returned in every unit of the same kind.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UnitError("value must be a number")
    src = _resolve(from_unit)
    if to_unit is not None:
        dst = _resolve(to_unit)
        if dst.kind != src.kind:
            raise UnitError(
                f"cannot convert {src.kind} ({src.symbol}) to {dst.kind} ({dst.symbol})"
            )
        base = value * src.factor
        result = base / dst.factor
        return {
            "input": {"value": value, "unit": src.symbol, "korean": src.korean},
            "output": {"value": _round(result), "unit": dst.symbol, "korean": dst.korean},
            "formula": f"{value} {src.symbol} × {src.factor:g} ÷ {dst.factor:g}",
            "kind": src.kind,
        }

    base = value * src.factor
    outputs = []
    for unit in UNITS.values():
        if unit.kind != src.kind:
            continue
        outputs.append(
            {
                "unit": unit.symbol,
                "korean": unit.korean,
                "value": _round(base / unit.factor),
            }
        )
    outputs.sort(key=lambda o: -abs(o["value"]))
    return {
        "input": {"value": value, "unit": src.symbol, "korean": src.korean},
        "kind": src.kind,
        "outputs": outputs,
    }


def _round(value: float) -> float:
    """Round to 6 significant decimals without trailing float noise."""
    return float(f"{value:.10g}")
