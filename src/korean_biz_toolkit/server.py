"""Korean Biz Toolkit — MCP server for Korean business date, amount and unit work.

Tools are deliberately deterministic: no network calls, no API keys, no
personal data. Every answer carries the legal article or conversion basis it
was derived from, so an agent can quote it and a human can check it.
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import date, datetime
from functools import wraps
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__
from .amounts import format_amount as _format_amount
from .amounts import parse_amount as _parse_amount
from .business_days import WeekendPattern, add_business_days, count_business_days, is_working_day
from .business_number import validate_number
from .data import overlay_metadata
from .holidays import (
    SUPPORTED_END,
    SUPPORTED_START,
    WEEKDAY_KO,
    holidays_between,
    holidays_for_year,
    long_weekends,
    next_holidays,
)
from .units import convert_unit, list_units
from .vat import vat_calculate

__all__ = ["build_http_app", "main", "main_http", "mcp", "server"]

logger = logging.getLogger("korean_biz_toolkit")

KST = ZoneInfo("Asia/Seoul")

HOLIDAY_BASIS = (
    "「관공서의 공휴일에 관한 규정」(대통령령 제36290호, 2026-04-30 공포, "
    "2026-05-01·2026-05-11 시행) 및 「공휴일에 관한 법률」(법률 제21338호). "
    "음력은 한국천문연구원 음양력 기준."
)

INSTRUCTIONS = """\
Korean Biz Toolkit answers the Korean-specific facts an AI agent needs when it
writes quotations, invoices, contracts or delivery plans for Korea:

- public holidays and substitute holidays (공휴일·대체공휴일), including the
  2026 addition of 노동절 and 제헌절
- working-day arithmetic (영업일 계산) with Korean holiday calendar
- Korean amount wording (일금 …원정, 만/억 shorthand) and the reverse
- 사업자등록번호 / 법인등록번호 check-digit validation
- 평·㎡, 근·kg, 되·L, 자·cm conversions
- 부가가치세 splitting (공급가액·세액·합계)

Everything is computed locally: no API key, no network call, no personal data.
Dates are handled as ISO `YYYY-MM-DD` in the Asia/Seoul calendar. If a date is
outside 2021-08-04 ~ 2035-12-31 the tool says so instead of guessing.
Temporary holidays (임시공휴일) are included for past years from official
announcements; future ones cannot exist yet, so re-check near the date.
"""

mcp = MCPServer(
    name="korean-biz-toolkit",
    title="Korean Biz Toolkit",
    version=__version__,
    instructions=INSTRUCTIONS,
    website_url="https://github.com/hahaysh/korean-biz-toolkit",
)

# MCPize and some gateways look for a `server` attribute.
server = mcp

_READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

DateStr = Annotated[str, Field(description="Date in ISO form, e.g. 2027-02-08")]


def _friendly_errors(func):
    """Show our own validation messages to the model instead of a bare crash.

    The SDK turns any exception other than ToolError into "Error executing tool
    <name>", which tells an agent nothing; every domain error here already
    carries an actionable sentence.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ToolError:
            raise
        except ValueError as exc:  # AmountError, UnitError, VatError, HolidayRangeError …
            raise ToolError(str(exc)) from exc

    return wrapper


def _today() -> date:
    return datetime.now(KST).date()


def _parse_date(value: str, field: str) -> date:
    text = (value or "").strip()
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(
            f"{field} must be an ISO date (YYYY-MM-DD), got {value!r}"
        ) from exc


def _weekday_ko(d: date) -> str:
    return WEEKDAY_KO[d.weekday()]


# --------------------------------------------------------------------------
# Tool 1 — holidays
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_holidays",
    title="Korean public holidays (공휴일)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_holidays(
    year: Annotated[
        int | None,
        Field(description="Gregorian year to list, e.g. 2027", ge=2021, le=2035),
    ] = None,
    start_date: Annotated[
        str | None, Field(description="Range start (ISO date). Use with end_date.")
    ] = None,
    end_date: Annotated[
        str | None, Field(description="Range end (ISO date). Use with start_date.")
    ] = None,
    upcoming: Annotated[
        int | None,
        Field(
            description="Instead of a year: the next N holidays from as_of. e.g. 3",
            ge=1,
            le=20,
        ),
    ] = None,
    include_temporary: Annotated[
        bool,
        Field(description="Include election days and 임시공휴일 (default true)"),
    ] = True,
    as_of: Annotated[
        str | None,
        Field(description="Reference date for days_until / upcoming. Default: today (KST)"),
    ] = None,
) -> dict:
    """List Korean public holidays with substitute days and the article behind each.

    Use it for: "쉬는 날 알려줘", delivery or deadline planning, or checking whether
    a Korean office is closed. Covers 2021-08-04 ~ 2035-12-31.

    Substitute holidays (대체공휴일) are computed from the decree: a holiday that
    falls on Saturday/Sunday or collides with another holiday moves to the next
    free day; 1월 1일 and 현충일 never get a substitute. Rows marked
    `kind="substitute"` say which holiday they replace.

    Election days and 임시공휴일 are included when `include_temporary` is true,
    but future 임시공휴일 cannot be known before the Government announces them.
    """
    reference = _parse_date(as_of, "as_of") if as_of else _today()

    if upcoming is not None:
        items = next_holidays(reference, upcoming)
        if not include_temporary:
            items = [h for h in items if h.kind not in ("temporary", "election")]
        return {
            "query": {"upcoming": upcoming, "as_of": reference.isoformat()},
            "count": len(items),
            "holidays": _with_days_until(items, reference),
            "basis": HOLIDAY_BASIS,
            "data": overlay_metadata(),
        }

    if year is not None and (start_date or end_date):
        raise ValueError("pass either year or start_date/end_date, not both")

    if start_date or end_date:
        if not (start_date and end_date):
            raise ValueError("start_date and end_date must be given together")
        start = _parse_date(start_date, "start_date")
        end = _parse_date(end_date, "end_date")
        items = holidays_between(start, end)
        if not include_temporary:
            items = [h for h in items if h.kind not in ("temporary", "election")]
        return {
            "query": {"start_date": start.isoformat(), "end_date": end.isoformat()},
            "count": len(items),
            "holidays": _with_days_until(items, reference),
            "basis": HOLIDAY_BASIS,
            "data": overlay_metadata(),
        }

    target_year = year if year is not None else reference.year
    items = holidays_for_year(target_year)
    if not include_temporary:
        items = [h for h in items if h.kind not in ("temporary", "election")]
    partial = target_year == SUPPORTED_START.year
    return {
        "query": {"year": target_year, "as_of": reference.isoformat()},
        "count": len(items),
        "holidays": _with_days_until(items, reference),
        "long_weekends": long_weekends(target_year, minimum=3),
        "next": _with_days_until(next_holidays(reference, 2), reference),
        "coverage": {
            "from": SUPPORTED_START.isoformat(),
            "to": SUPPORTED_END.isoformat(),
            "partial_year": partial,
        },
        "basis": HOLIDAY_BASIS,
        "data": overlay_metadata(),
        "note": (
            "임시공휴일 and future election days are not predictable; they appear "
            "only after the Government announces them. Verify near the date."
        ),
    }


def _with_days_until(items, reference: date) -> list[dict]:
    out = []
    for h in items:
        row = h.as_dict()
        row["days_until"] = (h.date - reference).days
        out.append(row)
    return out


# --------------------------------------------------------------------------
# Tool 2 — working days
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_business_days",
    title="Korean working-day arithmetic (영업일)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_business_days(
    start_date: DateStr,
    mode: Annotated[
        Literal["check", "add", "between"],
        Field(
            description=(
                "check: is start_date a working day? "
                "add: move `days` working days from start_date (negative = backwards, 0 = next working day). "
                "between: count working days from start_date to end_date."
            )
        ),
    ] = "between",
    end_date: Annotated[
        str | None, Field(description="Required for mode=between (ISO date)")
    ] = None,
    days: Annotated[
        int | None,
        Field(
            description="Required for mode=add: working days to move (negative = backwards)",
            ge=-10000,
            le=10000,
        ),
    ] = None,
    weekend: Annotated[
        WeekendPattern,
        Field(
            description=(
                "sat_sun (기본, 토·일 휴무) / sun (일요일만 휴무, 토요일 근무) / none (주 7일)"
            )
        ),
    ] = "sat_sun",
    count_holidays: Annotated[
        bool, Field(description="Exclude public holidays (default true)")
    ] = True,
) -> dict:
    """Korean working-day maths: deadline=N영업일 후, or 영업일 수 between two dates.

    Example: an invoice dated 2026-12-24 with "7영업일 내 지급" — call
    mode="add", days=7 and you get the deadline, with the holidays it skipped.

    Holidays follow the Korean public-holiday calendar (대체공휴일 포함). Use
    `weekend="sun"` for offices that work Saturdays.
    """
    start = _parse_date(start_date, "start_date")

    if mode == "check":
        working = is_working_day(start, weekend, count_holidays)
        from .holidays import holiday_map

        return {
            "date": start.isoformat(),
            "weekday": _weekday_ko(start),
            "is_working_day": working,
            "holidays": [h.as_dict() for h in holiday_map(start.year).get(start, ())],
            "weekend": weekend,
            "count_holidays": count_holidays,
        }

    if mode == "add":
        if days is None:
            raise ValueError("days is required when mode='add'")
        return add_business_days(start, days, weekend, count_holidays)

    if mode == "between":
        if end_date is None:
            raise ValueError("end_date is required when mode='between'")
        end = _parse_date(end_date, "end_date")
        return count_business_days(start, end, weekend, count_holidays)

    raise ValueError(f"unknown mode {mode!r}; use check, add or between")


# --------------------------------------------------------------------------
# Tool 3 — amount wording
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_format_amount",
    title="Korean amount wording (일금 …원정)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_format_amount(
    amount: Annotated[int, Field(description="KRW amount as an integer, e.g. 12345678")],
) -> dict:
    """Turn a number into the Korean wording used on contracts, invoices and cheques.

    Returns `digits` ("12,345,678"), `korean` ("천이백삼십사만 오천육백칠십팔"),
    `korean_check` ("일금 일천이백삼십사만오천육백칠십팔원정"), `compact`
    ("1,234만 5,678원") and a 조/억/만/원 breakdown.
    """
    return _format_amount(amount)


@mcp.tool(
    name="kr_parse_amount",
    title="Read a Korean amount (한글 금액 → 숫자)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_parse_amount(
    text: Annotated[
        str,
        Field(
            description=(
                "Korean amount text, e.g. '1억 2,345만원', '일금 삼천만 원정', "
                "'3,500,000원', '1.5억'"
            )
        ),
    ],
) -> dict:
    """Read an amount written in Korean into an integer KRW value.

    Handles 일금/원정 markers, 만·억·조 shorthand, 천·백·십, Korean numerals and
    decimals before a large unit ('1.5억' = 150,000,000).
    """
    return _parse_amount(text)


# --------------------------------------------------------------------------
# Tool 4 — business number
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_validate_business_number",
    title="Korean business number check (사업자등록번호)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_validate_business_number(
    number: Annotated[
        str,
        Field(
            description="사업자등록번호 (10 digits) or 법인등록번호 (13 digits); hyphens allowed"
        ),
    ],
) -> dict:
    """Check the check digit of a 사업자등록번호 or 법인등록번호.

    Returns `valid`, the formatted number ("124-81-00998") and why it failed.
    This verifies the number's internal checksum only; whether the business is
    actually registered needs the National Tax Service status API.
    """
    return validate_number(number)


# --------------------------------------------------------------------------
# Tool 5 — units
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_convert_unit",
    title="Korean unit conversion (평·근·되·자)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_convert_unit(
    value: Annotated[float, Field(description="Number to convert, e.g. 84")],
    from_unit: Annotated[
        str,
        Field(description="Source unit: m2, pyeong(평), jeongbo(정보), kg, geun(근), L, doe(되), ja(자), cm …"),
    ],
    to_unit: Annotated[
        str | None,
        Field(
            description="Target unit of the same kind. Omit to get every unit of that kind."
        ),
    ] = None,
) -> dict:
    """Convert Korean traditional units: 평↔㎡, 근↔kg, 되/말↔L, 자↔cm, 돈↔g.

    Omit `to_unit` to get the value in every unit of the same kind — that also
    lists the available units. 84㎡ with from_unit="m2" gives 25.41평.
    """
    return convert_unit(value, from_unit, to_unit)


# --------------------------------------------------------------------------
# Tool 6 — VAT
# --------------------------------------------------------------------------


@mcp.tool(
    name="kr_vat",
    title="Korean VAT split (부가가치세)",
    annotations=_READ_ONLY,
)

@_friendly_errors
def kr_vat(
    amount: Annotated[int, Field(description="Amount in KRW, e.g. 1000000", ge=0)],
    mode: Annotated[
        Literal["from_supply", "from_total", "from_vat"],
        Field(
            description=(
                "from_supply: amount is 공급가액 (VAT added). "
                "from_total: amount is 합계 including VAT. "
                "from_vat: amount is the VAT itself."
            )
        ),
    ] = "from_supply",
    rate: Annotated[
        float, Field(description="VAT rate, 0.1 = 10% (default)", ge=0, le=1)
    ] = 0.1,
    rounding: Annotated[
        Literal["floor", "round", "ceil"],
        Field(description="Won rounding of the computed VAT (default floor, 원 미만 절사)"),
    ] = "floor",
) -> dict:
    """Split an amount into 공급가액 / 부가가치세 / 합계 for a Korean tax invoice.

    1,000,000 from_supply → supply 1,000,000, VAT 100,000, total 1,100,000.
    1,100,000 from_total → supply 1,000,000, VAT 100,000 (no rounding drift).
    """
    return vat_calculate(amount, mode, rate, rounding)


# --------------------------------------------------------------------------
# Resources
# --------------------------------------------------------------------------


@mcp.resource(
    "kr://holidays/{year}",
    name="Korean public holidays for a year",
    description="JSON list of Korean public holidays, substitute holidays, election days and 임시공휴일 for a year (2021-2035).",
    mime_type="application/json",
)
def holiday_resource(year: str) -> str:
    import json

    items = holidays_for_year(int(year))
    return json.dumps(
        {
            "year": int(year),
            "holidays": [h.as_dict() for h in items],
            "basis": HOLIDAY_BASIS,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource(
    "kr://units/catalog",
    name="Korean unit catalog",
    description="Every unit the converter knows, with its exact factor and a note on its legal status.",
    mime_type="application/json",
)
def units_resource() -> str:
    import json

    return json.dumps(list_units(), ensure_ascii=False, indent=2)


@mcp.resource(
    "kr://rules/summary",
    name="Holiday and tax rules this server applies",
    description="Plain-language summary of the Korean statutes the server reproduces, with decree numbers and effective dates.",
    mime_type="text/markdown",
)
def rules_resource() -> str:
    return RULES_SUMMARY


RULES_SUMMARY = f"""\
# Rules this server reproduces

## Public holidays
「관공서의 공휴일에 관한 규정」 (대통령령 제36290호, 2026-04-30 공포)
- 시행 2026-05-01: 노동절(5월 1일)이 공휴일이 되었습니다.
- 시행 2026-05-11: 제2조제2호가 「국경일에 관한 법률」에 따른 국경일 전체를
  가리키게 되어 제헌절(7월 17일)이 18년 만에 공휴일로 돌아왔습니다.
- 대체공휴일(제3조): 국경일·부처님오신날·노동절·어린이날·기독탄신일이 토요일이나
  일요일과 겹치면, 설날·추석 연휴가 일요일과 겹치면, 이 날들이 평일에 다른
  공휴일과 겹치면 그 다음 첫 번째 비공휴일이 대체공휴일이 됩니다.
  대체공휴일이 토요일이면 그다음으로 넘어갑니다(제3조③).
  1월 1일과 현충일은 대체공휴일 대상이 아닙니다.
- 개정 전 조문(대통령령 제33448호, 2023-05-04 ~ 2026-04-30)에는 노동절·제헌절이
  없었고, 부처님오신날의 토·일 대체는 2023-05-04부터 적용되었습니다.
  서버는 날짜에 따라 그때 시행되던 조문을 그대로 적용합니다.

## 음력
설날(음력 1/1), 부처님오신날(음력 4/8), 추석(음력 8/15)은 한국천문연구원
음양력 자료로 양력 변환합니다.

## 선거일·임시공휴일
규칙으로 계산할 수 없어 정부·선관위 공고를 확인해 데이터로 넣었습니다
(2022 대선·지선, 2023-10-02, 2024 총선·10-01, 2025-01-27·06-03, 2026 지선).
앞으로의 임시공휴일은 공고 전에는 존재하지 않습니다.

## 세금
부가가치세법 제30조 세율 10%. 서버는 공급가액·세액·합계 분할만 계산하며
신고·발행 판단은 하지 않습니다.

## 단위
평은 1평 = 400/121㎡(3.305785㎡)로 계산합니다. 근(600g), 되(1.8L),
자(10/33m)는 한국 도량형 관행값이며 법정 계량단위가 아닙니다.

## 지원 범위
{SUPPORTED_START.isoformat()} ~ {SUPPORTED_END.isoformat()}
"""


# --------------------------------------------------------------------------
# Prompts
# --------------------------------------------------------------------------


@mcp.prompt(
    name="korean_invoice",
    title="Draft a Korean invoice or quotation",
    description="Draft a Korean 견적서/세금계산서 line with correct 금액 표기 and VAT split.",
)
def prompt_korean_invoice(
    item: str = "용역 대금",
    supply_amount: str = "1000000",
    buyer: str = "거래처",
    supplier: str = "와글넷",
) -> str:
    return f"""\
Write a Korean invoice for {supplier} → {buyer}.

1. Call kr_format_amount with amount={supply_amount} to get the 일금 …원정 wording.
2. Call kr_vat with amount={supply_amount}, mode="from_supply" for 공급가액/세액/합계.
3. Present: 품목({item}), 공급가액, 부가가치세, 합계, 금액 한글 표기.
4. Keep the numbers exactly as the tools return them; do not recompute by hand.
"""


@mcp.prompt(
    name="korean_deadline",
    title="Work out a Korean deadline in working days",
    description="Convert 'N영업일 이내' into a calendar date using the Korean holiday calendar.",
)
def prompt_korean_deadline(
    start_date: str = "2026-12-24", business_days: str = "7", task: str = "지급"
) -> str:
    return f"""\
A Korean contract says {task} must happen within {business_days}영업일 from {start_date}.

1. Call kr_business_days with start_date="{start_date}", mode="add", days={business_days}.
2. Report the resulting date and weekday, and list the holidays it skipped.
3. If any 날짜 is near a 임시공휴일 announcement window, add that the date may move.
"""


# --------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------


def _configure_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def build_http_app():
    """Starlette app: MCP at /mcp plus an unauthenticated /health endpoint."""
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    path = os.getenv("MCP_HTTP_PATH", "/mcp")
    stateless = os.getenv("MCP_STATELESS", "1") not in ("0", "false", "False")
    app = mcp.streamable_http_app(
        streamable_http_path=path,
        stateless_http=stateless,
    )

    async def health(_: Request) -> JSONResponse:  # pragma: no cover - trivial
        return JSONResponse(
            {
                "status": "ok",
                "server": mcp.name,
                "version": __version__,
                "transport": "streamable-http",
                "endpoint": path,
            }
        )

    app.router.routes.append(Route("/health", health, methods=["GET"]))
    return app


def main() -> None:
    """Run with stdio by default, or HTTP when a PORT is provided."""
    _configure_logging()
    transport = os.getenv("MCP_TRANSPORT")
    port = os.getenv("PORT")
    if transport is None:
        transport = "http" if port else "stdio"

    if transport in ("http", "streamable-http", "streamable_http"):
        main_http()
    else:
        logger.info("starting korean-biz-toolkit on stdio")
        mcp.run(transport="stdio")


def main_http() -> None:
    """Run the streamable-HTTP transport with a /health endpoint."""
    import uvicorn

    _configure_logging()
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    app = build_http_app()
    logger.info("starting korean-biz-toolkit on http://%s:%s/mcp", host, port)
    uvicorn.run(app, host=host, port=port, log_level=os.getenv("LOG_LEVEL", "info").lower())


if __name__ == "__main__":  # pragma: no cover
    main()
