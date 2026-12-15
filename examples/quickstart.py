"""Run the seven tools directly, without an MCP client.

    uv run python examples/quickstart.py

Useful for a smoke test, for screenshots, and as a copy-paste reference of what
each tool returns.
"""

from __future__ import annotations

import json
from datetime import date

from korean_biz_toolkit.amounts import format_amount, parse_amount
from korean_biz_toolkit.business_days import add_business_days, count_business_days
from korean_biz_toolkit.business_number import validate_number
from korean_biz_toolkit.holidays import holidays_for_year, next_holidays
from korean_biz_toolkit.units import convert_unit
from korean_biz_toolkit.vat import vat_calculate


def show(title: str, payload) -> None:
    print(f"\n=== {title}")
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


def main() -> None:
    print("Korean Biz Toolkit — 7 tools")
    show("kr_holidays 2027 (first 3)", [h.as_dict() for h in holidays_for_year(2027)][:3])
    show("next 2 holidays from today", [h.as_dict() for h in next_holidays(date(2026, 12, 15), 2)])
    show("kr_business_days add 7 from 2026-12-24", add_business_days(date(2026, 12, 24), 7))
    show(
        "kr_business_days between 2027-02-08 and 2027-02-12",
        count_business_days(date(2027, 2, 8), date(2027, 2, 12)),
    )
    show("kr_format_amount 12,345,678", format_amount(12_345_678))
    show("kr_parse_amount '1억 2,345만원'", parse_amount("1억 2,345만원"))
    show("kr_validate_business_number 124-81-00998", validate_number("124-81-00998"))
    show("kr_convert_unit 84㎡ → 평", convert_unit(84, "m2", "pyeong"))
    show("kr_vat 1,100,000 from_total", vat_calculate(1_100_000, "from_total"))


if __name__ == "__main__":
    main()
