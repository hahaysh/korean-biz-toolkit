# Korean Biz Toolkit — 한국 업무용 MCP 서버

**AI 에이전트가 한국 날짜·금액·단위를 틀리지 않게.**

견적서·세금계산서·계약 조항·납기 계획을 쓰는 LLM이 자주 틀리는 것만 모아 둔
MCP 서버입니다. *2027년 2월 9일은 쉬는 날인가?*, *1,234만 5,678원을 계약서에
어떻게 쓰나?*, *이 사업자등록번호가 맞나?*, *84㎡는 몇 평?*, *이 금액의 부가세는?*

도구 7개. API 키 없음, 네트워크 호출 없음, 개인정보 없음. 모든 응답에 근거 조문과
환산 계수를 함께 돌려주므로 사람이 그대로 검증할 수 있습니다.

```jsonc
// kr_holidays {"year": 2026}
{"count": 22, "holidays": [
  {"date": "2026-05-01", "weekday": "금", "name": "노동절", "kind": "public", "article": "제2조 제6호"},
  {"date": "2026-07-17", "weekday": "금", "name": "제헌절", "kind": "public", "article": "제2조 제2호"},
  {"date": "2026-08-17", "weekday": "월", "name": "대체공휴일(광복절)", "kind": "substitute",
   "article": "제3조 제1항 제1호", "substitutes_for": ["광복절"]}
]}
```

## 무엇을 해결하나

| 문제 | 흔한 LLM 실수 | 이 서버 |
| --- | --- | --- |
| 대체공휴일 | 없는 휴일을 만들거나 대체일을 빠뜨림 | 조문 그대로 계산, 날짜별로 시행되던 판(개정 전/후)까지 구분 |
| 2026년 개정: **노동절(5/1)**·**제헌절(7/17)** 공휴일 지정 | "5월 1일은 근무일"이라고 답함 | 2026-05-01·2026-05-11 시행분 반영 |
| 계약서 금액 표기 | `일금 12345678원정`, 만/억 묶음 오류 | `일금 일천이백삼십사만오천육백칠십팔원정` |
| 사업자등록번호 | 10자리면 유효하다고 가정 | 체크섬 검증 + `124-81-00998` 형식 |
| 84㎡ ↔ 평 | 3.3을 곱함(약 0.15% 오차) | 정확히 400/121 |
| 부가세 분리 | 10% 더하고 원 단위에서 어긋남 | 공급가액·세액·합계가 서로 맞아떨어짐 |

## 설치

Python 3.10 이상. **stdio**(로컬 클라이언트)와 **Streamable HTTP**(호스팅·MCPize·
Cloud Run)를 모두 지원합니다.

```bash
git clone https://github.com/hahaysh/korean-biz-toolkit.git
cd korean-biz-toolkit
uv sync            # 또는 pip install -e .
```

### Claude Desktop / Claude Code

```json
{
  "mcpServers": {
    "korean-biz-toolkit": {
      "command": "uv",
      "args": ["run", "--directory", "/절대경로/korean-biz-toolkit",
               "python", "-m", "korean_biz_toolkit.server"]
    }
  }
}
```

### Cursor / VS Code / 명령 실행이 가능한 클라이언트

```
command: python -m korean_biz_toolkit.server
env:     PYTHONPATH=/절대경로/korean-biz-toolkit/src
```

### 호스팅(HTTP)

```bash
PORT=8080 python -m korean_biz_toolkit.server      # MCP: http://localhost:8080/mcp
curl localhost:8080/health                         # {"status":"ok", ...}
```

`https://<호스트>/mcp`를 Streamable HTTP를 지원하는 MCP 클라이언트에 넣으면 됩니다.
기본값이 무상태(`MCP_STATELESS=1`)라 세션 고정 없이 로드밸런서 뒤에서 동작합니다.

## 도구

| 도구 | 쓰임 | 예시 |
| --- | --- | --- |
| `kr_holidays` | 연도·기간·다가오는 공휴일 목록(대체공휴일, 근거 조문 포함) | `{"year": 2027}` |
| `kr_business_days` | 날짜 확인(`check`), N영업일 후(`add`), 사이 영업일 수(`between`) | `{"start_date":"2026-12-24","mode":"add","days":7}` → `2027-01-06` |
| `kr_format_amount` | 숫자 → `일금 …원정`, `1,234만 5,678원`, 조/억/만 분해 | `{"amount":12345678}` |
| `kr_parse_amount` | `1억 2,345만원`, `일금 삼천만 원정`, `1.5억` → 정수 원 | `{"text":"1억 2,345만원"}` → `123450000` |
| `kr_validate_business_number` | 사업자등록번호(10자리)·법인등록번호(13자리) 체크섬 | `{"number":"124-81-00998"}` |
| `kr_convert_unit` | 평↔㎡, 근↔kg, 되·말↔L, 자↔cm, 돈↔g, 정보·단보 | `{"value":84,"from_unit":"m2","to_unit":"pyeong"}` → `25.41` |
| `kr_vat` | 공급가액·부가가치세·합계 양방향 계산 | `{"amount":1100000,"mode":"from_total"}` → 공급가액 `1000000`, 세액 `100000` |

리소스: `kr://holidays/{year}`, `kr://units/catalog`, `kr://rules/summary`
(실제로 적용 중인 규정·조문 번호).
프롬프트: `korean_invoice`, `korean_deadline`.

## 정확성

- 공휴일은 「관공서의 공휴일에 관한 규정」(대통령령 제36290호, 2026-04-30)과 그
  이전 판을 따릅니다. **조회 날짜에 시행되던 판**으로 대체공휴일 대상과 번호를
  결정하므로, 2022년 날짜에 2026년 규칙을 잘못 적용하지 않습니다.
- 설날·부처님오신날·추석은 한국천문연구원 음양력 자료로 양력 변환합니다.
- 2024·2025·2026·2027년 공표 달력과 대조하는 테스트가 포함되어 있습니다
  (`tests/test_holidays.py`). 2027년은 「2027년 월력요항」과 일치합니다
  (공휴일 24일, 대체공휴일 7일).
- 선거일과 임시공휴일은 규칙이 아니라 데이터입니다. 정부가 실제로 지정한 날만
  출처와 함께 넣었습니다(`src/korean_biz_toolkit/data/temporary_holidays.json`).
  앞으로의 임시공휴일은 공고 전에는 존재하지 않습니다.

근거 자료 전체: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md)

## 의도적인 한계

- 지원 기간은 **2021-08-04 ~ 2035-12-31**입니다. 벗어나면 추측하지 않고 오류로
  알려 줍니다.
- `kr_validate_business_number`는 체크섬만 봅니다. 실제 등록 여부는 국세청
  사업자등록 상태조회가 필요합니다.
- 근은 600g(고기·채소 관행)입니다. 과일 일부는 400g 관행이 있어 응답에 함께
  적어 둡니다.
- 부가세는 법정 세율 10%(부가가치세법 제30조)입니다. 영세율·면세·신고 판단은
  하지 않습니다.
- 아무것도 저장·전송하지 않습니다. 계정도 키도 개인정보도 없습니다.

## 개발

```bash
uv sync                       # 개발 의존성 포함
uv run pytest                 # 90개: 단위 계산, 프로토콜, stdio, HTTP
uv run pytest -k http         # 전송 계층 테스트만
```

구조와 설계 판단, 확장 지점: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 호스팅과 가격

MCPize 유료 호스팅에 바로 올릴 수 있게 준비되어 있습니다(`mcpize.yaml`,
자격증명 불필요). 권장 요금제와 근거는 [docs/PRICING.md](docs/PRICING.md),
마켓 등록 문안은 [docs/MCPIZE_LISTING.md](docs/MCPIZE_LISTING.md).

## 라이선스

MIT — 직접 호스팅·포크·내장 모두 자유입니다. 파는 것은 코드가 아니라 SLA가 붙은
호스팅입니다. [LICENSE](LICENSE) 참고.
