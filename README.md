# coin — 퀀트 트레이딩 파이프라인 (j1 → j5)

> AI 작업 기준: [`AI_SPEC.md`](AI_SPEC.md) (SSOT)  
> 사람 운영 매뉴얼: [`HUMAN_GUIDE.md`](HUMAN_GUIDE.md)  
> 튜닝 마이그레이션: [`docs/migration/j4_TO_j3_MIGRATION_GUIDE.md`](docs/migration/j4_TO_j3_MIGRATION_GUIDE.md)

---

## 레이어 개요 / Layer Overview

| Layer | 역할 | 대표 디렉토리 |
|---|---|---|
| **j0_config** | 개인 계좌 설정·비밀정보 연결 | raw API 키: Git 제외 `j0_config/secret.py`; 계좌 설정: Git 제외 `j0_config/account_info.py`; 공통 설정: `j0_config/infrastructure/` |
| **j1_data_pipeline** | 브로커/시장데이터 수집·정규화 | `j1_data_pipeline/phase00_trading_engine/{bithumb,KIS,yfinance}/client.py` |
| **j2_strategy** | 전략 계약·시그널 생성 | `j2_strategy/decision/base/`, `j2_strategy/decision/validated/` |
| **j3_back_test** | 백테스트·분석·시각화·튜닝 | `phase01_infrastructure`(공통 DB/백테스트 메서드/시각화/튜닝 유틸) → `phase02_backtest` → `phase03_analysis` → `phase04_tuning` |
| **j5_trading** | 모의/실거래 실행 | `j5_trading/phase02_execution/example/{macd_single,portfolio_rebalancing}/` |

> 구 `j4_tuning/`은 **`j3_back_test/phase04_tuning/`**으로 흡수되었습니다 (AI_SPEC §2.3, ChangeLog 1.0.2).

---

## 빠른 시작 (Runbook)

### 0) 환경 준비
```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path ".\j0_config\secret.py")) {
    Copy-Item ".\j0_config\secret.example.py" ".\j0_config\secret.py"
}
if (-not (Test-Path ".\j0_config\account_info.py")) {
    Copy-Item ".\j0_config\account_info.example.py" ".\j0_config\account_info.py"
}
# API 키와 DB 비밀번호는 j0_config/secret.py에, 계좌 정보는 account_info.py에 입력하세요.
```

### Ubuntu
```bash
# 현재 터미널에서 가상환경 활성화
source ./run_ubuntu.sh

# 특정 Python 파일 실행
./run_ubuntu.sh [--pause] <python-script> [args...]
```

`source ./run_ubuntu.sh`는 `.venv`를 준비하고 현재 셸에서 활성화합니다. 직접 실행하면 지정한 Python 파일을 가상환경에서 실행합니다. 두 방식 모두 최초 실행 시 `requirements_ubuntu.txt`의 패키지를 설치합니다. 저장소에는 단일 기본 실행 파일이 없으므로 실행할 스크립트 경로를 지정하세요. `--pause`를 앞에 붙이면 실행이 끝난 뒤 터미널 창이 바로 닫히지 않습니다.

> `.gitignore`는 Git 추적만 막습니다. 이 저장소가 OneDrive에 있다면 secret.py도 OneDrive 동기화 예외에 넣거나 저장소를 로컬 전용 위치로 옮기세요.

### 1) j1 — 시장 데이터 준비 (한 번만 검증)
- 브로커 `client.py`를 임포트해서 `get_minute_candles(...)`가 반환하는 DataFrame이
  - 컬럼: `Open, High, Low, Close, Volume` (대소문자 정확히 — AI_SPEC §3.1)
  - 인덱스명: `Time`
  임을 확인합니다.
- 자세한 내용: [`j1_data_pipeline/README.md`](j1_data_pipeline/README.md)

### 2) j2 — 전략 선택
- `j2_strategy/decision/validated/` 중 하나의 전략을 import 후
  `strategy.generate_signal(df) → Signal` 형태로 단일 Signal 객체가 나오는지 확인.
- 자세한 내용: [`j2_strategy/README.md`](j2_strategies/README.md)

### 3) j3 — 백테스트 → 분석 → 튜닝
```powershell
# 3-1. MACD 백테스트 예제
Set-Location ".\j3_back_test\phase02_backtest\example\macd_gradient_norm"
python step02_collect_data.py
python step04_run_backtest.py

```

고정 비율 리밸런싱의 백테스트·튜닝·Hermes 1회 실행은 [현재 J4 실행 가이드](j4_do_strategies/rebalancing_fixed/README.md)를 참고하세요.

### 4) j5 — 모의/실거래
```powershell
Set-Location "..\..\..\..\j5_trading\phase02_execution\example\macd_single"
# step01_config.py에서 EXECUTION_MODE='paper' 확인
python step04_run_trading.py
```
- 충분히 검증한 뒤에만 `EXECUTION_MODE='live'`로 전환하세요.
- 안전 체크리스트: [`HUMAN_GUIDE.md`](HUMAN_GUIDE.md) §8.4

### 5) 포트폴리오 리밸런싱
```powershell
Set-Location "..\..\..\..\j3_back_test\phase02_backtest\example\portfolio_rebalancing"
python step02_collect_data.py
python step03_run_backtest.py

Set-Location "..\..\..\..\j5_trading\phase02_execution\example\portfolio_rebalancing"
python step02_run_trading.py
```

---

## 다음 레이어로 넘어가는 조건

| 현 레이어 | 넘어가는 조건 |
|---|---|
| j1 | 임의 1개 ticker에서 OHLCV DataFrame 취득 성공 |
| j2 | `generate_signal()`이 `Signal` 객체 반환 |
| j3/phase02 | 콘솔에 ` 데이터 수집 완료!` + 손익 요약 출력 |
| j3/phase03 | `BACKTEST_RESULT_CSV` 기반 차트 HTML 생성 |
| j3/phase04 | `results/*_tuning.xlsx` + `results/*_scope_comparison.html` 생성 |
| j5 paper | 수일간 오류 없이 주문 로그 생성 |

---

## 관련 문서

- [`AI_SPEC.md`](AI_SPEC.md) — AI 작업 규약(SSOT)
- [`HUMAN_GUIDE.md`](HUMAN_GUIDE.md) — 사람 운영 매뉴얼
- [`ROADMAP.md`](ROADMAP.md) — 향후 작업 백로그
- [`j2_strategy/SIGNAL.md`](j2_strategies/SIGNAL.md) — Signal 계약 세부

