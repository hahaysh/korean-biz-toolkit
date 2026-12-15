"""MCP protocol surface: tools, resources, prompts, errors (in-memory transport)."""

from __future__ import annotations

import json

import pytest

from korean_biz_toolkit.server import mcp

from .conftest import connected_client

CASES = {
    "kr_holidays": {"year": 2027},
    "kr_business_days": {"start_date": "2026-12-24", "mode": "add", "days": 7},
    "kr_format_amount": {"amount": 12345678},
    "kr_parse_amount": {"text": "1억 2,345만원"},
    "kr_validate_business_number": {"number": "124-81-00998"},
    "kr_convert_unit": {"value": 84, "from_unit": "m2", "to_unit": "pyeong"},
    "kr_vat": {"amount": 1000000},
}

EXPECTED_TOOLS = set(CASES)


@pytest.mark.asyncio
async def test_server_identity() -> None:
    assert mcp.name == "korean-biz-toolkit"
    assert mcp.version == "0.1.0"
    assert "Korean" in (mcp.instructions or "")


@pytest.mark.asyncio
async def test_list_tools() -> None:
    async with connected_client() as client:
        listed = await client.list_tools()
    names = {tool.name for tool in listed.tools}
    assert EXPECTED_TOOLS <= names
    for tool in listed.tools:
        assert tool.description and len(tool.description) > 40, tool.name
        assert tool.input_schema["type"] == "object"
        assert tool.annotations is not None


@pytest.mark.asyncio
async def test_required_arguments_declared() -> None:
    async with connected_client() as client:
        listed = await client.list_tools()
    by_name = {tool.name: tool for tool in listed.tools}
    assert by_name["kr_business_days"].input_schema["required"] == ["start_date"]
    assert by_name["kr_format_amount"].input_schema["required"] == ["amount"]
    assert "start_date" in by_name["kr_business_days"].input_schema["properties"]


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(CASES))
async def test_each_tool_returns_json(name: str) -> None:
    async with connected_client() as client:
        result = await client.call_tool(name, CASES[name])
    assert not result.is_error, result
    payload = json.loads(result.content[0].text)
    assert isinstance(payload, dict) and payload


@pytest.mark.asyncio
async def test_holiday_tool_content() -> None:
    async with connected_client() as client:
        result = await client.call_tool("kr_holidays", {"year": 2026, "as_of": "2026-12-15"})
    payload = json.loads(result.content[0].text)
    assert payload["count"] == 22
    by_date = {h["date"]: h for h in payload["holidays"]}
    assert by_date["2026-07-17"]["name"] == "제헌절"
    assert by_date["2026-05-01"]["name"] == "노동절"
    assert by_date["2026-03-02"]["kind"] == "substitute"
    assert by_date["2026-03-02"]["substitutes_for"] == ["3·1절"]
    assert payload["long_weekends"]


@pytest.mark.asyncio
async def test_holidays_upcoming_mode() -> None:
    async with connected_client() as client:
        result = await client.call_tool(
            "kr_holidays", {"upcoming": 2, "as_of": "2026-12-15"}
        )
    payload = json.loads(result.content[0].text)
    assert [h["date"] for h in payload["holidays"]] == ["2026-12-25", "2027-01-01"]


@pytest.mark.asyncio
async def test_holidays_range_and_filters() -> None:
    async with connected_client() as client:
        ranged = await client.call_tool(
            "kr_holidays", {"start_date": "2026-05-01", "end_date": "2026-07-31"}
        )
        filtered = await client.call_tool(
            "kr_holidays", {"year": 2025, "include_temporary": False}
        )
        upcoming = await client.call_tool(
            "kr_holidays", {"upcoming": 3, "include_temporary": False, "as_of": "2025-01-20"}
        )
    dates = [h["date"] for h in json.loads(ranged.content[0].text)["holidays"]]
    assert dates == ["2026-05-01", "2026-05-05", "2026-05-24", "2026-05-25", "2026-06-03", "2026-06-06", "2026-07-17"]
    assert all(
        h["kind"] not in ("temporary", "election")
        for h in json.loads(filtered.content[0].text)["holidays"]
    )
    assert "2025-01-27" not in [h["date"] for h in json.loads(upcoming.content[0].text)["holidays"]]


@pytest.mark.asyncio
async def test_year_and_range_conflict() -> None:
    async with connected_client() as client:
        result = await client.call_tool(
            "kr_holidays", {"year": 2027, "start_date": "2027-01-01", "end_date": "2027-02-01"}
        )
    assert result.is_error
    assert "either year or start_date" in result.content[0].text


@pytest.mark.asyncio
async def test_business_days_check_mode() -> None:
    async with connected_client() as client:
        result = await client.call_tool(
            "kr_business_days", {"start_date": "2027-02-09", "mode": "check"}
        )
    payload = json.loads(result.content[0].text)
    assert payload["is_working_day"] is False
    assert payload["holidays"][0]["kind"] == "substitute"


@pytest.mark.asyncio
async def test_bad_date_is_a_tool_error() -> None:
    async with connected_client() as client:
        result = await client.call_tool("kr_holidays", {"year": 2020})
    assert result.is_error
    text = result.content[0].text
    assert "outside the supported range" in text or "greater than or equal" in text


@pytest.mark.asyncio
async def test_malformed_date_message() -> None:
    async with connected_client() as client:
        result = await client.call_tool("kr_business_days", {"start_date": "2027.02.09"})
    assert result.is_error
    assert "ISO date" in result.content[0].text


@pytest.mark.asyncio
async def test_resources() -> None:
    async with connected_client() as client:
        listed = await client.list_resources()
        uris = {str(r.uri) for r in listed.resources}
        assert "kr://units/catalog" in uris
        assert "kr://rules/summary" in uris

        units = await client.read_resource("kr://units/catalog")
        catalog = json.loads(units.contents[0].text)
        assert len(catalog["units"]) >= 20

        rules = await client.read_resource("kr://rules/summary")
        assert "제3조" in rules.contents[0].text
        assert "2026-05-11" in rules.contents[0].text


@pytest.mark.asyncio
async def test_holiday_resource_by_template() -> None:
    async with connected_client() as client:
        listed = await client.list_resource_templates()
        templated = [t for t in listed.resource_templates if "holidays" in t.uri_template]
        assert templated
        data = await client.read_resource("kr://holidays/2027")
    payload = json.loads(data.contents[0].text)
    assert payload["year"] == 2027
    assert len(payload["holidays"]) == 24


@pytest.mark.asyncio
async def test_prompts() -> None:
    async with connected_client() as client:
        listed = await client.list_prompts()
        names = {p.name for p in listed.prompts}
        assert {"korean_invoice", "korean_deadline"} <= names
        prompt = await client.get_prompt("korean_invoice", {"supply_amount": "2000000"})
    text = prompt.messages[0].content.text
    assert "kr_vat" in text and "2000000" in text
