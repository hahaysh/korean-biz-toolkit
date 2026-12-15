# MCPize listing copy and deploy steps

## Deploy (after the user approves publishing)

```bash
npm install -g mcpize          # CLI
mcpize login                   # e-mail verification
cd products/item-12-mcp-server
mcpize deploy                  # builds with mcpize.yaml, gives https://<name>.mcpize.run
```

The server has **no secrets and no credentials**, so there is nothing to configure:
MCPize's gateway authenticates and meters, the container only computes.

Smoke test after deploy:

```bash
curl https://<name>.mcpize.run/health
# {"status":"ok","server":"korean-biz-toolkit","version":"0.1.0","transport":"streamable-http","endpoint":"/mcp"}
```

Then in the dashboard: set visibility, pricing tiers, and (optionally) x402.

## Listing fields

**Name**
`Korean Biz Toolkit — 공휴일·영업일·금액·부가세`

**Tagline (≤ 80 chars)**
Korean holidays, working days, 원정 amounts, VAT and 평 — computed, not guessed.

**Short description (≤ 300 chars)**
Give your agent a correct Korean business calendar and money layer: 공휴일·대체공휴일
(including the 2026 노동절·제헌절 change), N영업일 deadlines, 일금 …원정 wording,
사업자등록번호 checks, 평↔㎡, and 부가가치세 splits. No API keys, no personal data.

**Long description**

> LLMs write Korean invoices and delivery promises with confident, wrong details:
> a substitute holiday that does not exist, a deadline counted over 설날, a contract
> amount spelled 일금 일이삼사오원정.
>
> Korean Biz Toolkit is an MCP server that answers those questions from the
> statutes themselves — 「관공서의 공휴일에 관한 규정」 as amended on 2026-04-30
> (노동절 and 제헌절 are public holidays again), with the article number attached to
> every date so a human can check it.
>
> Seven tools: holidays (year / range / upcoming), working-day arithmetic
> (check, add, between), Korean amount formatting and parsing, 사업자등록번호 and
> 법인등록번호 check digits, Korean unit conversion (평·근·되·자), and VAT splitting.
> Plus resources for the holiday table and the exact rules in force.
>
> - 2021-08-04 ~ 2035-12-31, verified against the published calendars of 2024–2027
> - No API keys, no network egress, no personal data — answers are computed locally
> - Stateless Streamable HTTP, so it drops behind any gateway

**Categories**: Productivity · Finance & Accounting · Data & Analytics
**Keywords**: korea, korean, holiday, 공휴일, 대체공휴일, business day, 영업일, calendar,
invoice, 세금계산서, VAT, 부가가치세, 사업자등록번호, 평, pyeong, unit conversion, deadline

**Use cases to show in the listing**

1. "계약서 7영업일 이내 지급 조항의 실제 날짜를 계산해 줘" → `kr_business_days`
2. "견적서에 금액을 일금 …원정으로 쓰고 부가세를 분리해 줘" → `kr_format_amount` + `kr_vat`
3. "거래처 사업자등록번호가 형식상 맞는지 봐 줘" → `kr_validate_business_number`
4. "84㎡가 몇 평인지, 2027년 설 연휴가 언제인지" → `kr_convert_unit` + `kr_holidays`

**Screenshots to capture** (not yet made)
1. Holiday list output for 2027 with 대체공휴일 highlighted
2. `kr_business_days` add → 2027-01-06 with skipped days visible
3. Amount formatting: 12,345,678 → 일금 …원정
4. VAT split table

## Directory submissions after MCPize

| Directory | What is needed | Notes |
| --- | --- | --- |
| Official MCP registry | `server.json` (already in the repo) + `mcp-publisher` | `io.github.hahaysh/korean-biz-toolkit`; needs the GitHub repo to exist first |
| Smithery | repo URL + `smithery.yaml` optional | free listing, no revenue |
| Glama | repo URL | auto-crawls GitHub |
| PulseMCP | repo URL | weekly crawl |
| MCP.so | repo URL | free |

The free OSS repo is the discovery channel; MCPize is the paid endpoint. Do not
reverse that order — the comparables in the business analysis all grew that way.

## What not to claim

- Do not promise "all Korean public holidays forever" — 임시공휴일 exists.
- Do not claim legal or tax advice; the tools cite law and split numbers.
- Do not claim registration-status verification (only check digits).
