"""VAT splitting."""

from __future__ import annotations

import pytest

from korean_biz_toolkit.vat import VatError, vat_calculate


def test_from_supply() -> None:
    out = vat_calculate(1_000_000)
    assert (out["supply_amount"], out["vat"], out["total"]) == (1_000_000, 100_000, 1_100_000)
    assert out["check"]["matches_total"] is True


def test_from_total_has_no_drift() -> None:
    out = vat_calculate(1_100_000, mode="from_total")
    assert (out["supply_amount"], out["vat"], out["total"]) == (1_000_000, 100_000, 1_100_000)


def test_from_vat() -> None:
    out = vat_calculate(100_000, mode="from_vat")
    assert (out["supply_amount"], out["vat"], out["total"]) == (1_000_000, 100_000, 1_100_000)


@pytest.mark.parametrize(
    "rounding,expected_vat",
    [("floor", 3_333), ("round", 3_333), ("ceil", 3_334)],
)
def test_rounding(rounding: str, expected_vat: int) -> None:
    out = vat_calculate(33_333, rounding=rounding)  # 3,333.3
    assert out["vat"] == expected_vat


def test_round_half_up() -> None:
    assert vat_calculate(3_335, rounding="round")["vat"] == 334  # 333.5 → 334


def test_zero_rate() -> None:
    out = vat_calculate(500_000, rate=0)
    assert out["vat"] == 0 and out["total"] == 500_000


def test_errors() -> None:
    with pytest.raises(VatError):
        vat_calculate(-1)
    with pytest.raises(VatError):
        vat_calculate(1000, rate=1.5)
    with pytest.raises(VatError):
        vat_calculate(1000, mode="from_vat", rate=0)
    with pytest.raises(VatError):
        vat_calculate(1000, mode="nonsense")  # type: ignore[arg-type]
