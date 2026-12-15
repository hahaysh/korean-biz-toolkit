"""사업자등록번호 / 법인등록번호 check digits."""

from __future__ import annotations

import pytest

from korean_biz_toolkit.business_number import BusinessNumberError, validate_number


@pytest.mark.parametrize(
    "number",
    [
        "124-81-00998",  # 삼성전자
        "220-81-62517",  # 네이버
        "120-81-47521",  # 카카오
        "105-81-78078",  # LG전자
    ],
)
def test_known_valid_business_numbers(number: str) -> None:
    out = validate_number(number)
    assert out["valid"] is True
    assert out["kind"] == "business"
    assert out["formatted"] == number


def test_typo_is_caught() -> None:
    out = validate_number("124-81-00997")
    assert out["valid"] is False
    assert "check digit does not match" in out["reasons"][0]


def test_formatting_roundtrip() -> None:
    out = validate_number("1248100998")
    assert out["formatted"] == "124-81-00998"
    assert out["digits"] == "1248100998"


def _corporate_check(body: str) -> str:
    total = 0
    for digit, weight in zip((int(c) for c in body), (1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2)):
        product = digit * weight
        total += product // 10 + product % 10
    return str((10 - total % 10) % 10)


def test_corporate_number_rules() -> None:
    body = "110111000624"
    number = body + _corporate_check(body)
    out = validate_number(number)
    assert out["valid"] is True
    assert out["kind"] == "corporate"
    assert out["formatted"] == f"{number[:6]}-{number[6:]}"
    # flipping the check digit must fail
    wrong = number[:-1] + str((int(number[-1]) + 1) % 10)
    assert validate_number(wrong)["valid"] is False


def test_bad_input() -> None:
    with pytest.raises(BusinessNumberError):
        validate_number("123-45-6789")  # 9 digits
    with pytest.raises(BusinessNumberError):
        validate_number("124-81-0099a")
