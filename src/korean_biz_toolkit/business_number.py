"""Check-digit validation for Korean business and corporate registration numbers.

Only the check digit is verified. Whether a number is *registered* can be
confirmed only through the National Tax Service (사업자등록 상태조회) or the
court registry (법인등기부), both of which need an API key or a fee.
"""

from __future__ import annotations

import re

__all__ = ["BusinessNumberError", "validate_number"]

_BUSINESS_WEIGHTS = (1, 3, 7, 1, 3, 7, 1, 3, 5)
_CORPORATE_WEIGHTS = (1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2)


class BusinessNumberError(ValueError):
    """Raised when the input is not a 10- or 13-digit registration number."""


def _digits(text: str) -> str:
    if not isinstance(text, str):
        raise BusinessNumberError("number must be a string")
    cleaned = re.sub(r"[\s\-]", "", text.strip())
    if not cleaned.isdigit():
        raise BusinessNumberError(f"{text!r} contains characters other than digits and hyphens")
    return cleaned


def _business_valid(digits: str) -> bool:
    body = [int(c) for c in digits[:9]]
    total = sum(d * w for d, w in zip(body, _BUSINESS_WEIGHTS))
    total += (body[8] * 5) // 10
    check = (10 - total % 10) % 10
    return check == int(digits[9])


def _corporate_valid(digits: str) -> bool:
    total = 0
    for d, w in zip((int(c) for c in digits[:12]), _CORPORATE_WEIGHTS):
        product = d * w
        total += product // 10 + product % 10
    check = (10 - total % 10) % 10
    return check == int(digits[12])


def validate_number(number: str) -> dict:
    """Validate a 사업자등록번호 (10 digits) or 법인등록번호 (13 digits)."""
    digits = _digits(number)
    if len(digits) == 10:
        is_valid = _business_valid(digits)
        kind = "business"
        formatted = f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
        label = "사업자등록번호"
    elif len(digits) == 13:
        is_valid = _corporate_valid(digits)
        kind = "corporate"
        formatted = f"{digits[:6]}-{digits[6:]}"
        label = "법인등록번호"
    else:
        raise BusinessNumberError(
            f"expected 10 digits (사업자등록번호) or 13 digits (법인등록번호), got {len(digits)}"
        )

    reasons = []
    if is_valid:
        reasons.append("check digit matches")
    else:
        reasons.append("check digit does not match — likely a typo")

    return {
        "input": number,
        "kind": kind,
        "label_ko": label,
        "digits": digits,
        "formatted": formatted,
        "valid": is_valid,
        "check_digit": digits[-1],
        "reasons": reasons,
        "note": (
            "Check-digit validation only. Actual registration status requires the "
            "국세청 사업자등록 상태조회 API or the 법인등기부."
        ),
    }
