# Data sources, licences and verification

Everything this server returns is either **statutory text turned into code** or a
**conversion factor with a public definition**. There is no scraped data, no
licensed database and no personal data. This file records where each fact comes
from, when it was checked, and what the licence position is.

Verification date for everything below: **2026-12-15**.

## 1. Public holidays (공휴일)

| Item | Source | Licence / position |
| --- | --- | --- |
| Holiday list | 「공휴일에 관한 법률」 (법률 제21338호, 2026-02-10 공포, 2026-05-11 시행) | Statutes are not protected by copyright (저작권법 제7조). Free to reproduce. |
| Substitute holidays (대체공휴일) | 「관공서의 공휴일에 관한 규정」 (대통령령 제36290호, 2026-04-30 공포, 2026-05-01·05-11 시행), 제3조 | Same. |
| Earlier era used for past dates | 대통령령 제33448호 (2023-05-04 시행) 제2조·제3조 전문개정본 | Same. |
| Lunar → solar dates | 한국천문연구원(KASI) 음양력 table, via `korean-lunar-calendar` 0.4.0 (MIT) | KASI publishes 월력요항 as public data; the package is MIT and redistributable. |
| Election days | 중앙선거관리위원회 election schedule (임기만료 선거) | Public announcement. |
| 임시공휴일 | 인사혁신처 보도자료 / 관보 공고 (each entry carries its own source string) | Public announcement. |

### What changed in 2026 (and why an LLM gets it wrong)

- **2026-05-01**: 노동절(5월 1일) became a public holiday (법률 제21543호, 2026-04-09).
- **2026-05-11**: 제2조제2호 now points at 「국경일에 관한 법률」에 따른 국경일 as a
  whole, which brought 제헌절(7월 17일) back as a public holiday after 18 years, and
  both new holidays get substitute days (제3조제1항제1호).
- The decree renumbered subparagraphs accordingly: 5 부처님오신날, 6 노동절,
  7 어린이날, 8 현충일, 9 추석 연휴, 10 기독탄신일.
  The server returns the article number of the era in force on the queried date.

### Cross-checks used in the test suite

| Year | Reference | Result |
| --- | --- | --- |
| 2024 | 한국천문연구원 2024년 달력자료 | match (plus 2024-10-01 임시공휴일, announced later) |
| 2025 | 한국천문연구원 2025년 달력자료 | match (plus 2025-01-27 임시공휴일, 2025-06-03 대선) |
| 2026 | 2026년 공휴일 목록 (개정령 반영, 22일) | match |
| 2027 | 「2027년 월력요항」 (우주항공청공고 제2026-0078호, 2026-06-29 관보) — 24일, 대체공휴일 7일 | match |

References:
- 국가법령정보센터: <https://www.law.go.kr/법령/관공서의공휴일에관한규정>
- 「공휴일에 관한 법률」: <https://www.law.go.kr/법령/공휴일에관한법률>
- KASI 달력자료: <https://astro.kasi.re.kr/kor/life/post/calendarData?year=2027>
- 인사혁신처 "올해부터 노동절, 제헌절 공휴일로" (2026-04-29): <https://www.gov.kr/portal/ntnadmNews/4732472>

### What is *not* in the data

- Future 임시공휴일 (a government decision, announced days or weeks ahead).
- Election days for elections whose date has not been fixed by the NEC.
- Regional observances, company holidays, 근로자의 날 for private employers only
  (that name no longer exists separately — 노동절 is now the statutory term).

## 2. Amounts (금액 표기)

Pure language rules, no data: 일금 …원정, 만/억/조 grouping, 천·백·십 reading,
Korean numerals. Conventions follow standard contract/bank usage; the two
variants (`korean` without a leading 일, `korean_check` with it) cover both.

## 3. Business registration numbers

The check-digit algorithms are public:
- 사업자등록번호: weights 1,3,7,1,3,7,1,3,5 plus the tens digit of the 9th digit ×5.
- 법인등록번호: weights 1,2,1,2… with digit sums, 13 digits.

Test vectors are the published numbers of listed companies (삼성전자
124-81-00998, 네이버 220-81-62517, 카카오 120-81-47521).

**Not included**: 주민등록번호 handling. Validating a resident number means
receiving personal data; a server that never sees it cannot leak it. If a user
needs that, it belongs in their own form code, not in a third-party MCP server.

## 4. Units

| Unit | Factor | Note |
| --- | --- | --- |
| 평 | 400/121 ㎡ = 3.305785 ㎡ | 비법정단위; the 400/121 fraction is exact, so 평↔㎡ round-trips |
| 정보 / 단보 | 3,000평 / 300평 | Land registry usage |
| 근 | 600 g | Meat/vegetable custom; fruit sometimes 400 g — returned with the answer |
| 관 | 3.75 kg | Korean traditional weight |
| 돈 / 냥 | 3.75 g / 37.5 g | Gold trade |
| 되 / 말 / 홉 | 1.8 L / 18 L / 0.18 L | Grain measure, metric conversion custom |
| 자(척) | 10/33 m = 30.303 cm | Korean traditional length |
| inch/ft/yd/mile | exact SI definitions | for imported specs |

The 평 fraction 400/121 is a definition rather than a measurement; the others are
customs that vary by trade, so the server states the convention in the answer.

## 5. Tax

부가가치세법 제30조: 10%. The server splits amounts and rounds at the 원
(default 절사). It does not decide 과세표준, 영세율, 면세 or 신고 obligations, and
says so in every response.

## 6. What the server never does

- No outbound network requests at runtime.
- No storage, no logging of inputs beyond the platform's request logs.
- No collection of names, resident numbers, card numbers or addresses.
