<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img alt="PharmaSkills" src="docs/assets/wordmark-light.svg" width="420">
  </picture>
</p>

# PharmaSkills

**제약 분야 AI 에이전트를 위한 테스트된 엔진.**

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.de.md">Deutsch</a> ·
  <a href="README.fr.md">Français</a>
</p>

> 이 문서는 번역본입니다. 기준 문서는 영어 [README.md](README.md)이며, 번역은 늦게 갱신될 수 있습니다.

PharmaSkills는 스킬 모음이 아니라 하나의 생태계입니다. 의약품 개발 생애주기를 아는 36개의 스킬이 테스트를 거친 결정론적 엔진, MCP 서버, 실시간 데이터 커넥터, 체커 위에서 동작합니다. 표적 발굴부터 허가 라벨까지: SDTM, Define-XML, ADaM, 프로토콜, CSR, E2B(R3) 안전성 사례, CMC. **에이전트가 초안을 쓰고, 도구가 계산하고 검사하며, 사람이 검토합니다.**

| 36개 스킬 | 104개 CLI 명령 | 115개 MCP 도구 | 18,771건 SDTM 레코드, 100% 일치 |
| :---: | :---: | :---: | :---: |
| 9개 생애주기 단계 | 결정론적, 바이트 단위 동일 | 모든 MCP 에이전트용 | 합성 시험 2건에서 오류 0 |

**하나의 엔진, 모든 단계.** 아래 기록은 합성 데이터로 실제 실행한 6건으로, 수명 주기 단계마다 하나씩입니다: 원시 EDC 내보내기로 만든 SDTM, 화합물 프로파일, 인체 첫 투여 용량, 시험 표본 크기, 안전성 신호 선별, ICH Q3A 불순물 기준값. 모든 숫자는 모델이 아니라 테스트된 코드에서 나옵니다.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.svg">
    <img alt="합성 데이터 터미널 기록, 수명 주기 단계마다 한 장면: pharmaskills sdtm run과 bench sdtm이 검증 오류 0건, 레코드 100% 일치로 SDTM을 생성하고, chem profile이 화합물을 Lipinski와 Veber 기준으로 평가하고, stats hed가 인체 첫 투여 용량을 계산하고, stats sample-size가 군당 64명을 반환하고, stats disproportionality가 자체 주의 사항과 함께 PRR, ROR, IC를 계산하고, cmc impurity-thresholds가 ICH Q3A 기준값을 제시합니다" src="docs/assets/demo-light.svg" width="100%">
  </picture>
</p>

```bash
uvx pharmaskills setup     # 발견된 모든 에이전트에 도구, 36개 스킬, MCP 서버를 설치
```

> PharmaSkills의 모든 출력은 자격을 갖춘 사람이 검토해야 하는 **초안**이며, **GxP 밸리데이션을 거친 소프트웨어가 아닙니다**. [DISCLAIMER.md](DISCLAIMER.md)를 참고하세요.

## 왜 PharmaSkills인가

제약 분야의 AI 스킬 대부분은 프롬프트일 뿐입니다. 모델이 지시를 읽고 SDTM 변수를 매핑하고, 통제 용어를 고르고, 표본 크기를 계산한 뒤 자기 작업을 스스로 채점합니다. 아무도 검사하지 않고, 같은 요청이 내일은 다른 답을 낼 수 있습니다. PharmaSkills는 이 작업을 테스트된 코드에 맡깁니다. 두 개의 합성 시험에서 원시 EDC에서 SDTM으로의 변환은 검증 오류 0, 골드 데이터셋과 레코드 100% 일치, 재빌드할 때마다 바이트 단위로 동일합니다.

## 하나의 생태계

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ecosystem-dark.svg">
    <img alt="PharmaSkills 생태계: 에이전트가 36개 스킬을 사용하고, 스킬이 115개 MCP 도구 또는 104개 CLI 명령을 호출하며, 결정론적 엔진, 실시간 데이터 커넥터, 체커를 거쳐 자격 있는 사람의 검토로 넘어갑니다" src="docs/assets/ecosystem-light.svg" width="100%">
  </picture>
</p>

- **36개 스킬**: 생애주기 업무마다 하나씩. 표준의 구조, 템플릿, 참고 자료, 거부 규칙을 갖추고 있습니다.
- **결정론적 엔진**: 104개 CLI 명령. SDTM, Define-XML 2.1, ADaM, SEND, CDASH, E2B(R3), NCA, 표본 크기, HED, PRR/ROR/IC, 유효기간, ICH Q3 한도, ICER. 같은 입력이면 같은 출력.
- **MCP 서버**: Claude Code, Codex, Cursor, Gemini CLI, OpenCode 또는 모든 MCP 클라이언트가 호출할 수 있는 115개 도구.
- **실시간 데이터 커넥터**: PubMed, ClinicalTrials.gov, openFDA (FAERS), DailyMed, Open Targets, UniProt, ChEMBL, CDISC Library. 주장에는 PMID, NCT 같은 출처 ID가 붙습니다.
- **체커**: ICH E3, M4, M11, IB, PBRER, DSUR 필수 섹션, CSR의 모든 숫자를 표까지 추적, estimand, 동의서 요소와 가독성, 인용, 개인정보.
- **평가와 벤치마크**: 197개 평가 사례(적대적 사례 54개), 26개 안전성 및 정직성 테스트, 기준 계산, 회귀 방지.
- **합성 시험과 예제**: 완전한 합성 시험 2건(PSK-001, PSK-002)과 스킬마다 커밋된 예제 1개.
- **가드레일과 감사 추적**: 모든 문서에 초안 배너, 빠진 입력은 지어내지 않고 `[DATA NEEDED]`, 모든 보고서에 SHA-256 해시 매니페스트.

## 할 수 있는 일

- **원시 EDC를 시험 데이터 패키지로**: `pharmaskills sdtm run`이 SDTM 데이터셋, 매핑 명세, Define-XML 2.1, 리뷰어 가이드 초안을 만들고 검증과 수정을 반복합니다. `adam build`는 ADSL과 ADAE를 도출합니다.
- **숫자가 맞는 프로토콜과 계획**: `stats sample-size`는 공개된 기준값과 일치하고, `protocol check-estimands`는 ICH E9(R1)의 다섯 가지 속성을 검사합니다.
- **모든 숫자를 추적할 수 있는 보고서**: `docs trace-numbers`가 CSR의 각 숫자를 출처 표에 연결하고, `docs check-structure`가 구조를 검사합니다.
- **안전성 사례에서 E2B(R3)까지**: `safety build-e2b`와 `validate-e2b`. `stats disproportionality`는 openFDA FAERS에서 PRR, ROR, IC를 계산합니다.
- **발굴, 비임상, CMC 숫자를 코드로**: `chem profile`, `stats nca`, `stats hed`, `cmc impurity-thresholds`, `stats shelf-life`.

## 설치와 에이전트 연결

명령 하나면 됩니다([uv](https://docs.astral.sh/uv/) 필요). 발견된 모든 에이전트에 도구, 스킬, MCP 서버를 설치한 뒤 `doctor`를 실행합니다.

```bash
uvx pharmaskills setup                       # 이 컴퓨터에서 발견된 모든 에이전트
uvx pharmaskills setup --agent claude-code   # 또는 지정: codex, cursor, gemini-cli, opencode
uvx pharmaskills setup --dry-run             # 변경 내용만 표시
```

Claude Code에 직접 연결: `claude mcp add pharmaskills -- uvx pharmaskills mcp serve`. 다른 클라이언트는 `pharmaskills mcp install --client <agent> --dry-run`이 정확한 설정을 출력합니다. 그다음 이 저장소를 클론한 폴더(`git clone https://github.com/aiagentpro/pharmaskills`, 합성 연구 데이터가 들어 있음)에서 에이전트에게 이렇게 요청해 보세요.

> `synthetic/studies/PSK-001/raw`의 원시 EDC 내보내기를 SDTM으로 매핑하고 검토가 필요한 매핑을 보여 줘.

## 신뢰와 가드레일

- **초안이며 밸리데이션된 소프트웨어가 아닙니다**: 21 CFR Part 11 또는 EU GMP Annex 11을 준수하지 않습니다. `csv-gamp5` 스킬이 자체 용도에 맞는 밸리데이션 방법을 설명합니다.
- **결정론적**: 같은 입력은 어떤 운영체제에서도 바이트 단위로 같은 출력을 냅니다.
- **지어내지 않음**: 빠진 입력은 `[DATA NEEDED: ...]`가 됩니다.
- **로컬과 개인정보 보호**: 텔레메트리가 없습니다. 커넥터는 공개 데이터만 조회합니다.
- **라이선스 콘텐츠 미포함**: MedDRA, WHODrug, SNOMED CT, UMLS는 포함되지 않습니다.

전체 스킬 목록과 벤치마크는 영어 [README.md](README.md#skill-catalogue)를 참고하세요.

## 더 알아보기

[문서 사이트](https://aiagentpro.github.io/pharmaskills/) · [빠른 시작](docs/quickstart.md) · [CLI 레퍼런스](docs/reference/cli.md) · [MCP 도구](docs/reference/mcp-tools.md) · [기여 가이드](CONTRIBUTING.md) · [번역 가이드](docs/translations.md) · [변경 기록](CHANGELOG.md)

합성 데이터만 사용하세요. 이슈나 픽스처에 실제 환자 데이터, 기밀 문서, 라이선스 사전 내용을 넣지 마세요. 보안 문제는 비공개로 보고해 주세요([SECURITY.md](SECURITY.md)).

## 라이선스

코드: Apache-2.0([LICENSE](LICENSE), [NOTICE](NOTICE)). 예제와 합성 데이터: CC BY 4.0.
