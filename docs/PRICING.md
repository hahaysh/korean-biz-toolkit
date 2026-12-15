# Pricing recommendation

Context from the business case behind this server: MCPize takes 20%, creators keep
80%; successful comparables are free-OSS-then-paid-hosting (Advanced GSC MCP:
$4,902 MRR, 146 paying customers after 7 months), and per-call x402 billing alone
produced $0.95/month in a public experiment. **Subscriptions are the model;
per-call should be a side door, not the front door.**

## Recommended tiers

| Tier | Price | Included | Rationale |
| --- | --- | --- | --- |
| **Free** | $0 | 200 tool calls/day, all 7 tools, no card | Free tier exists to be discovered and to be used inside someone's agent. 200/day is enough for a single developer's agent, not enough for a product. |
| **Basic** | **$9/mo** | 10,000 calls/month, all tools, email support | The impulse tier: one coffee. This is where individual developers and small agencies land; it is also the tier that converts from free because the limit is hit during real work, not during evaluation. |
| **Pro** | **$29/mo** | 100,000 calls/month, batch/holiday-range endpoints, priority e-mail, 99.5% uptime target | Teams embedding the tools in an invoice or ERP workflow. Priced at the "tool I depend on" line, still below a junior developer's hour. |
| **Team/Enterprise** | $99+/mo | negotiated volume, SLA, invoice billing, self-host image, custom holiday overlays (company calendars) | Only after a paying team asks. Does not need to exist on day one. |

Yearly: two months free (17%) on Basic and Pro, as MCPize suggests.

## Unit economics

- Hosting: Cloud Run / MCPize hosting included in the 20% cut. At the scale of a
  stateless Python server with no I/O, cost per call is dominated by cold starts,
  not CPU.
- Marginal cost per 1,000 calls: effectively cents. The constraint is support,
  not compute.
- Break-even on time: 1 Basic subscriber covers the ~$0 infrastructure; 5 Pro
  subscribers ≈ $116/mo net ≈ a meaningful side income; 20 Pro ≈ $464/mo.

## What to gate (and what not to)

Gate **volume and convenience**, never correctness:
- Keep every tool available on the free tier (discovery and trust).
- Gate: daily/monthly call caps, holiday-range queries over a year, bulk endpoints
  (e.g. "holidays for 2027-2035" as one call), and the SLA.
- Do not gate: the legal citations, the caveats, or the `basis` field. An agent
  that cannot cite the article is worthless; removing it to upsell would break
  the product's only moat.

## Price-anchoring copy for the listing

> Free forever for a single agent: 200 calls a day.
> $9/month when your agent ships invoices for real.
> $29/month when a wrong deadline costs more than the subscription.

## Why not usage-based (x402) first

The published experiment (350k requests → 28 funded wallets → $0.95/month) shows
per-call micro-payments do not convert for developer tools. Keep x402 enabled for
agent-native buyers, but do not build the forecast on it.
