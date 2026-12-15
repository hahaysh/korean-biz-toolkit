# Korean Biz Toolkit — MCP server

**Korean dates, money and units that an AI agent can actually get right.**

An [MCP](https://modelcontextprotocol.io) server that answers the Korea-specific
questions an LLM routinely gets wrong when it writes a quotation, an invoice, a
contract clause or a delivery plan: *is 2027-02-09 a holiday?*, *how do I write
₩12,345,678 on a contract?*, *is this 사업자등록번호 plausible?*, *how many 평 is
84㎡?*, *how much VAT goes on this invoice?*

Seven tools. No API keys. No network calls. No personal data. Every answer
carries the statute or conversion factor it came from, so a human can check it.

```jsonc
// kr_holidays {"year": 2026}
{"count": 22, "holidays": [
  {"date": "2026-05-01", "weekday": "금", "name": "노동절", "kind": "public", "article": "제2조 제6호"},
  {"date": "2026-07-17", "weekday": "금", "name": "제헌절", "kind": "public", "article": "제2조 제2호"},
  {"date": "2026-08-17", "weekday": "월", "name": "대체공휴일(광복절)", "kind": "substitute",
   "article": "제3조 제1항 제1호", "substitutes_for": ["광복절"]}
]}
```

## What it solves

| Problem | What LLMs usually do | This server |
| --- | --- | --- |
| 대체공휴일 (substitute holidays) | invent a holiday, miss a substitute day | computes the decree, per era |
| 2026 change: **노동절 (5/1)** and **제헌절 (7/17)** became public holidays | still says they are working days | included, with the amendment date |
| 일금 …원정 wording on contracts | writes "일금 12345678원정" or wrong 만/억 grouping | exact Korean wording |
| 사업자등록번호 | assumes any 10 digits is valid | check digit + formatted output |
| 84㎡ ↔ 평 | multiplies by 3.3 (off by ~0.15%) | exact 400/121 |
| 부가가치세 split | adds 10% and rounds wrongly at the 원 | 공급가액 / 세액 / 합계 that reconcile |

## Install

Requires Python 3.10+. The server speaks **stdio** (local clients) and
**Streamable HTTP** (hosted clients, MCPize, Cloud Run).

```bash
git clone https://github.com/hahaysh/korean-biz-toolkit.git
cd korean-biz-toolkit
uv sync            # or: pip install -e .
```

### Claude Desktop / Claude Code

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "korean-biz-toolkit": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/korean-biz-toolkit",
               "python", "-m", "korean_biz_toolkit.server"]
    }
  }
}
```

### Cursor / VS Code / any client with a command

```
command: python -m korean_biz_toolkit.server
env:     PYTHONPATH=/absolute/path/korean-biz-toolkit/src
```

### Hosted (HTTP)

```bash
PORT=8080 python -m korean_biz_toolkit.server      # MCP at http://localhost:8080/mcp
curl localhost:8080/health                         # {"status":"ok", ...}
```

Add the URL `https://<host>/mcp` to any Streamable-HTTP MCP client. The server
runs stateless by default (`MCP_STATELESS=1`), so it works behind a load
balancer without session affinity.

## Tools

| Tool | Use it for | Example |
| --- | --- | --- |
| `kr_holidays` | holidays by year/range/upcoming, with 대체공휴일 and the article behind each | `{"year": 2027}` |
| `kr_business_days` | `check` a date, `add` N 영업일, `between` two dates | `{"start_date":"2026-12-24","mode":"add","days":7}` → `2027-01-06` |
| `kr_format_amount` | number → `일금 일천이백삼십사만오천육백칠십팔원정`, `1,234만 5,678원`, 조/억/만 breakdown | `{"amount":12345678}` |
| `kr_parse_amount` | `1억 2,345만원`, `일금 삼천만 원정`, `1.5억` → integer KRW | `{"text":"1억 2,345만원"}` → `123450000` |
| `kr_validate_business_number` | 사업자등록번호 (10) / 법인등록번호 (13) check digit | `{"number":"124-81-00998"}` |
| `kr_convert_unit` | 평↔㎡, 근↔kg, 되·말↔L, 자↔cm, 돈↔g, 정보·단보 | `{"value":84,"from_unit":"m2","to_unit":"pyeong"}` → `25.41` |
| `kr_vat` | 공급가액 / 부가가치세 / 합계 in either direction | `{"amount":1100000,"mode":"from_total"}` → supply `1000000`, VAT `100000` |

Resources: `kr://holidays/{year}`, `kr://units/catalog`, `kr://rules/summary`
(the exact rules and decree numbers being applied).
Prompts: `korean_invoice`, `korean_deadline`.

## Accuracy

- Holidays follow 「관공서의 공휴일에 관한 규정」 as amended by 대통령령 제36290호
  (2026-04-30) and the versions in force before it. The era in force on the
  queried date decides which holidays get substitutes — the engine reproduces
  each era instead of applying today's rule to 2022.
- Lunar dates (설날, 부처님오신날, 추석) come from the Korea Astronomy and Space
  Science Institute lunar table.
- The engine is checked against published calendars for 2024, 2025, 2026 and
  2027 in `tests/test_holidays.py` (2027 matches the 2027 월력요항, 24 days and
  7 substitute holidays).
- Election days and 임시공휴일 are data, not rules: only the days the Government
  actually designated are included (`src/korean_biz_toolkit/data/temporary_holidays.json`,
  each with its source). Future 임시공휴일 cannot exist before the announcement.

See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) for the full provenance.

## Limits (by design)

- Date range **2021-08-04 ~ 2035-12-31**. Outside it the tool says so instead of
  guessing.
- `kr_validate_business_number` checks the internal check digit only; registration
  status needs the 국세청 status API.
- 근 = 600 g (meat/vegetable custom); some fruit trades use 400 g — the tool
  returns the note with the answer.
- VAT is the statutory 10% (부가가치세법 제30조). 영세율·면세·신고 판단은 하지 않습니다.
- Nothing is stored, logged or sent anywhere. No account, no key, no PII.

## Development

```bash
uv sync                       # dev dependencies included
uv run pytest                 # 90 tests: units, protocol, stdio, HTTP
uv run pytest -k http         # transport tests only
```

Layout, design decisions and extension points: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Hosting and pricing

The package is ready for [MCPize](https://mcpize.com) paid hosting
(`mcpize.yaml`, zero credentials). Recommended tiers and the reasoning are in
[docs/PRICING.md](docs/PRICING.md); listing copy is in
[docs/MCPIZE_LISTING.md](docs/MCPIZE_LISTING.md).

## License

MIT — free to self-host, fork and embed. A hosted, SLA-backed version is the
thing being sold, not the code. See [LICENSE](LICENSE); data provenance and the
"not legal or tax advice" notice are in [NOTICE.md](NOTICE.md).

---

한국어 문서: [README.ko.md](README.ko.md)
