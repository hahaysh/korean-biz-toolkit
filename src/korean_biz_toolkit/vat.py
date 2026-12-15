"""Korean VAT (부가가치세) arithmetic for quotes and tax invoices."""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Literal

__all__ = ["VatError", "vat_calculate"]

Mode = Literal["from_supply", "from_total", "from_vat"]
Rounding = Literal["floor", "round", "ceil"]


class VatError(ValueError):
    """Raised for impossible inputs."""


def _apply(value: Decimal | int, rounding: Rounding) -> int:
    dec = value if isinstance(value, Decimal) else Decimal(value)
    if rounding == "floor":
        return int(dec.to_integral_value(rounding=ROUND_FLOOR))
    if rounding == "ceil":
        return int(dec.to_integral_value(rounding=ROUND_CEILING))
    # Korean commercial rounding: half up
    return int(dec.to_integral_value(rounding=ROUND_HALF_UP))


def vat_calculate(
    amount: float,
    mode: Mode = "from_supply",
    rate: float = 0.1,
    rounding: Rounding = "floor",
) -> dict:
    """Split a Korean invoice amount into 공급가액 / 부가가치세 / 합계.

    ``mode``
      * ``from_supply`` — ``amount`` is 공급가액 (net); VAT is added.
      * ``from_total``  — ``amount`` is 합계 (gross); VAT is taken out.
      * ``from_vat``    — ``amount`` is 부가가치세; net and gross are derived.
    """
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise VatError("amount must be a number")
    if amount < 0:
        raise VatError("amount must not be negative")
    if rate < 0 or rate > 1:
        raise VatError("rate must be between 0 and 1 (0.1 = 10%)")
    if mode not in ("from_supply", "from_total", "from_vat"):
        raise VatError(f"unknown mode {mode!r}")

    rate_dec = Decimal(str(rate))
    if mode == "from_supply":
        supply = _apply(Decimal(str(amount)), rounding)
        vat = _apply(Decimal(supply) * rate_dec, rounding)
        total = supply + vat
    elif mode == "from_total":
        total = _apply(Decimal(str(amount)), rounding)
        supply = _apply(Decimal(total) / (1 + rate_dec), rounding) if rate else total
        vat = total - supply
    else:  # from_vat
        if rate == 0:
            raise VatError("rate must be greater than 0 when deriving from VAT")
        vat = _apply(Decimal(str(amount)), rounding)
        supply = _apply(Decimal(vat) / rate_dec, rounding)
        total = supply + vat

    return {
        "mode": mode,
        "rate": rate,
        "rate_percent": round(rate * 100, 4),
        "rounding": rounding,
        "supply_amount": supply,
        "vat": vat,
        "total": total,
        "check": {
            "supply_plus_vat": supply + vat,
            "matches_total": supply + vat == total,
        },
        "note": "부가가치세법 제30조 세율 10%. 실제 신고·발행 금액은 거래 형태(영세율·면세·과세표준)에 따라 달라집니다.",
    }
