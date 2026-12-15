"""Korean amount wording and parsing."""

from __future__ import annotations

import pytest

from korean_biz_toolkit.amounts import AmountError, format_amount, parse_amount


@pytest.mark.parametrize(
    "amount,digits,compact",
    [
        (0, "0", "0원"),
        (1, "1", "1원"),
        (12345678, "12,345,678", "1,234만 5,678원"),
        (100000000, "100,000,000", "1억원"),
        (110000000, "110,000,000", "1억 1,000만원"),
        (1_000_000_000_000, "1,000,000,000,000", "1조원"),
        (-5000, "-5,000", "-5,000원"),
    ],
)
def test_format_shapes(amount: int, digits: str, compact: str) -> None:
    out = format_amount(amount)
    assert out["digits"] == digits
    assert out["compact"] == compact


def test_contract_wording() -> None:
    out = format_amount(12345678)
    assert out["korean"] == "천이백삼십사만오천육백칠십팔"
    assert out["korean_check"] == "일금 일천이백삼십사만오천육백칠십팔원정"
    assert out["units"] == {"경": 0, "조": 0, "억": 0, "만": 1234, "원": 5678}


def test_large_units() -> None:
    out = format_amount(1_234_567_890_123)
    assert out["korean"] == "일조이천삼백사십오억육천칠백팔십구만백이십삼"
    assert out["units"]["조"] == 1
    assert out["units"]["억"] == 2345


@pytest.mark.parametrize(
    "text,value",
    [
        ("1억 2,345만원", 123_450_000),
        ("일금 일억이천삼백사십오만육천칠백팔십구원정", 123_456_789),
        ("3,500,000원", 3_500_000),
        ("1.5억", 150_000_000),
        ("2천3백만", 23_000_000),
        ("오천만원", 50_000_000),
        ("십만", 100_000),
        ("0원", 0),
        ("삼억", 300_000_000),
        ("1조 2,000억원", 1_200_000_000_000),
    ],
)
def test_parse(text: str, value: int) -> None:
    assert parse_amount(text)["amount"] == value


def test_roundtrip() -> None:
    for value in (0, 7, 2500, 12345678, 999_999_999, 1_000_000_000_001, 12_345_000):
        text = format_amount(value)["korean_check"]
        assert parse_amount(text)["amount"] == value


def test_errors() -> None:
    with pytest.raises(AmountError):
        parse_amount("열심히")
    with pytest.raises(AmountError):
        parse_amount("")
    with pytest.raises(AmountError):
        parse_amount("1.5원")
    with pytest.raises(AmountError):
        format_amount(-(10**20))
    with pytest.raises(AmountError):
        format_amount(1.5)  # type: ignore[arg-type]
