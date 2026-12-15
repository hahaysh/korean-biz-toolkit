# Architecture

```
src/korean_biz_toolkit/
├── server.py          MCP surface: 7 tools, 3 resources, 2 prompts, HTTP app, entry points
├── holidays.py        the holiday engine (era-aware) + long weekends + upcoming
├── business_days.py   working-day arithmetic on top of the engine
├── amounts.py         number ↔ Korean wording
├── business_number.py 사업자등록번호 / 법인등록번호 checksums
├── units.py           평·근·되·자 catalog and conversion
├── vat.py             공급가액 / 세액 / 합계
├── data/
│   ├── __init__.py            overlay loader (+ metadata)
│   └── temporary_holidays.json  election days and 임시공휴일, each with a source
└── __main__.py        python -m korean_biz_toolkit
```

## Why the holiday engine is written this way

The naive implementation stores a list of holidays. That breaks in three ways
that matter for a paid tool:

1. **The law changes.** 2026-05-01 added 노동절, 2026-05-11 restored 제헌절. A static
   list silently rots (`docs/DATA_SOURCES.md` records the amendments).
2. **The rule changed over time.** 부처님오신날 got a Saturday/Sunday substitute only
   from 2023-05-04. Applying today's rule to 2022 dates produces a holiday that did
   not exist — and a wrong deadline.
3. **Substitutes are relative.** A substitute is "the first non-holiday after the
   colliding holiday", which depends on the other holidays of that year and on
   substitutes already assigned (제3조②③).

So the engine holds **eras** (which holidays exist, which subparagraph numbers they
carry, which of them are eligible for substitutes) and computes a window of
`year-1 … year+1` base holidays, then assigns substitutes chronologically,
skipping Saturdays and Sundays and already-taken days. `holidays_for_year(y)`
returns the slice of that window, which is how a December holiday whose
substitute lands in January stays correct.

Base holidays are `public`; computed ones are `substitute` with
`substitutes_for`; the overlay file supplies `election` and `temporary`. All four
kinds occupy a day, so a substitute never lands on an election day.

## Tools and their contracts

| Tool | Returns | Never does |
| --- | --- | --- |
| `kr_holidays` | holidays + `article`, `kind`, `days_until`, long weekends, coverage | guess a date outside 2021-08-04~2035-12-31 |
| `kr_business_days` | date arithmetic with the skipped days listed | assume a non-Korean weekend pattern silently |
| `kr_format_amount` | 4 renderings + 조/억/만/원 breakdown | accept decimals (KRW has none) |
| `kr_parse_amount` | integer + normalized reading | guess an ambiguous string |
| `kr_validate_business_number` | checksum verdict + formatted number | claim registration status |
| `kr_convert_unit` | converted value(s) + factor + note | convert across kinds |
| `kr_vat` | supply/VAT/total that reconcile | decide tax treatment |

Every response carries the basis (`basis`, `note`, `article`, `formula`) so the
model can quote it. Errors are raised as `ToolError`, which the SDK returns as
`is_error=true` **with the message** — the `_friendly_errors` decorator exists
because an uncaught exception would otherwise reach the model as
"Error executing tool <name>" with no explanation.

## Transport

- **stdio** is the default when `PORT` is unset — the path a local client uses.
- **Streamable HTTP** runs when `PORT` is set or `MCP_TRANSPORT=http`:
  `build_http_app()` mounts the MCP endpoint at `/mcp` (stateless by default so
  any instance can serve any request) and adds `GET /health` for platform health
  checks.
- Logging goes to **stderr** only; stdout belongs to the protocol.

## Extension points (in the order they will be needed)

1. **More Korean business utilities**: 주민등록번호-free form helpers, 도로명주소
   parsing, 사업자 상태조회 *only if* a key model is added (it would become the first
   credential, `credentials_mode: per_user`).
2. **Quota/auth for self-hosting**: MCPize meters for you; a self-hosted paid tier
   needs an API-key middleware and per-user counters (`X-MCPize-User-ID` is only
   present behind MCPize).
3. **Holiday overlay updates**: append to `temporary_holidays.json` with a source;
   bump `updated`; ship a patch release. A scheduled action can watch 인사혁신처
   announcements — that is the natural next automation.
4. **Caching**: `lru_cache` already memoises windows; for HTTP, responses are pure
   functions of the input, so a CDN in front of `/mcp` is safe for GET-style
   resources but not for the POST endpoint.

## Testing strategy

| Layer | File | What it proves |
| --- | --- | --- |
| Unit | `test_holidays.py` | matches published calendars 2024–2027; era rules; substitute invariants |
| Unit | `test_business_days.py`, `test_amounts.py`, `test_business_number.py`, `test_units.py`, `test_vat.py` | arithmetic, wording, checksums, conversions, rounding |
| Protocol | `test_protocol.py` | tool schemas, required args, resources, prompts, error surface |
| Transport | `test_stdio.py` | a real subprocess over stdin/stdout |
| Transport | `test_http.py` | uvicorn + `/health` + repeated stateless calls |

90 tests, ~3 seconds.
