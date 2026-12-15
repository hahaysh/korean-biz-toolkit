# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org).

## [0.1.0] — 2026-12-15

First MVP: a free, MIT-licensed MCP server ready for paid hosting.

### Added
- `kr_holidays` — Korean public holidays for a year, a range or the next N days,
  with 대체공휴일, the governing article (`제2조 제N호`), `days_until`, and
  long-weekend runs. Covers 2021-08-04 ~ 2035-12-31.
- `kr_business_days` — `check` / `add` / `between` with Korean holidays,
  `weekend="sat_sun" | "sun" | "none"`, and the list of skipped days.
- `kr_format_amount` — digits, Korean reading, `일금 …원정`, 만/억 shorthand,
  조/억/만/원 breakdown.
- `kr_parse_amount` — reads `1억 2,345만원`, `일금 삼천만 원정`, `1.5억`.
- `kr_validate_business_number` — 사업자등록번호 (10) / 법인등록번호 (13) check digits.
- `kr_convert_unit` — 평·정보·단보, 근·관·돈·냥, 되·말·홉, 자(척), metric/imperial.
- `kr_vat` — 공급가액 / 부가가치세 / 합계 in either direction, 원 단위 절사.
- Resources `kr://holidays/{year}`, `kr://units/catalog`, `kr://rules/summary`.
- Prompts `korean_invoice`, `korean_deadline`.
- Era-aware holiday engine: the decree version in force on the queried date decides
  the holiday set and substitute eligibility (2021-08-04, 2023-05-04, 2026-05-01,
  2026-05-11 boundaries).
- Overlay data for election days and 임시공휴일 (2022–2026), each with its source.
- Streamable HTTP transport with `GET /health`, stateless by default; stdio default
  when no `PORT` is set.
- `mcpize.yaml`, `server.json` (official registry), bilingual README, data
  provenance, pricing plan and launch checklist.
- 90 tests: unit, protocol (in-memory), stdio subprocess, HTTP transport.
