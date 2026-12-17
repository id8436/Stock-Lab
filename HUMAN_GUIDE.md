# HUMAN_GUIDE.md

> 사람 사용자를 위한 운영 매뉴얼입니다.  
> This document is a human-facing operating manual.

- AI 작업 기준서는 `AI_SPEC.md`를 따릅니다.
- 사람 사용자는 이 문서를 따라 환경 설정, 백테스트, 분석, 시각화, 튜닝, 실거래를 진행합니다.

---

## 0. 이 문서의 목적 / Purpose

이 문서는 **이 저장소를 실제로 사용하는 사람**이 아래 순서로 작업할 수 있도록 돕기 위한 운영 가이드입니다.

1. 개발 환경 준비 (`setup`)
2. 비밀 설정 준비 (`secret.py`)
3. 백테스트 데이터 수집 (`collect data`)
4. 백테스트 실행 (`run backtest`)
5. 결과 분석 (`analysis`)
6. 결과 시각화 (`visualization`)
7. 파라미터 튜닝 (`tuning`)
8. 모의거래/실거래 (`paper/live trading`)

---

## 1. 핵심 운영 원칙 / Core Operating Rules

### 1.1 `example`와 `personal`의 역할

- `example/`는 **공용 기준 예시(reference)** 입니다.
- `personal/`는 **개인 작업본(private workspace)** 입니다.
- 앞으로 `personal/`는 대응되는 `example/`와 **기본적으로 동일한 구조**를 갖는 것을 원칙으로 합니다.
- `personal/`는 Git에 올리지 않는 개인 실험/개별 함수/개별 설정 공간입니다.

### 1.2 현재 기준과 향후 기준

현재 저장소에는 일부 `personal/` 디렉토리가 아직 없거나 비어 있을 수 있습니다.

따라서 운영 원칙은 다음과 같습니다.

- **현재 실행 기준(current runnable reference)**: `example/`
- **개인화 작업 기준(future personal workspace)**: `personal/`
- 새 `personal/`를 만들 때는 대응 `example/`의 파일명, 단계 번호, 디렉토리 구조를 그대로 맞춥니다.

### 1.3 `personal/` 표준 대상 경로

아래 경로는 `example`와 대응되는 `personal/` 표준 대상입니다.

- `j3_back_test/phase02_backtest/example/macd_gradient_norm` ↔ (personal은 phase04로 통합됨)
- `j3_back_test/phase03_analysis/example/rebalancing_fixed_analysis` ↔ `j3_back_test/phase03_analysis/personal`
- `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning` (개별 전략 튜닝의 기준 실행 경로)
- `j3_back_test/phase04_tuning/all_strategies` (전체 전략 검증/비교 튜닝 배치 경로)
- `j5_trading/phase02_execution/example/macd_single` ↔ `j5_trading/phase02_execution/personal`

> 참고: `phase02_backtest/example`, `phase02_execution/example`은 여러 실행 예제가 각자 이름의 디렉토리로 공존하는 구조입니다
> (예: `macd_gradient_norm/`, `macd_single/`, `portfolio_rebalancing/`). 폴더명은 "그 안에서 실제로 활성화된 전략/기능"을 따릅니다.

---

## 2. 시작 전 준비 / Initial Setup

### 2.1 Python 환경 준비

이 저장소는 `requirements.txt` 기반으로 패키지를 설치합니다.

### 2.2 권장 설치 순서 (Windows PowerShell)

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> 이미 가상환경이 있다면 활성화만 하면 됩니다.

### 2.3 비밀 설정 파일 준비 / Prepare `secret.py`

`j0_config/step01_import_secret_info_example.py`를 `step01_import_secret_info.py`로 복사해 API 키·시크릿을
직접 입력하세요. `j0_config/step02_fill_account_info_example.py`도 `step02_fill_account_info.py`로 복사합니다.
계좌번호, 시장, 수수료와 필요한 키 연결만 계좌 파일에 적습니다. 모의/실전 여부는 실행 설정에서 선택합니다.
두 실제 파일은 `.gitignore`와 `.aiignore` 대상입니다.
과거 저장소 안에 있던 자격 증명은 노출된 것으로 보고 API 키와 DB 비밀번호를 교체하세요.

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin"
if (-not (Test-Path ".\j0_config\step01_import_secret_info.py")) {
    Copy-Item ".\j0_config\step01_import_secret_info_example.py" ".\j0_config\step01_import_secret_info.py"
}
if (-not (Test-Path ".\j0_config\step02_fill_account_info.py")) {
    Copy-Item ".\j0_config\step02_fill_account_info_example.py" ".\j0_config\step02_fill_account_info.py"
}
```

수정해야 할 대표 항목:

- API credentials in local `j0_config/step01_import_secret_info.py`
- Account numbers, broker/market/currency, fees, and key mappings in `step02_fill_account_info.py`

### 2.4 Git 정책 / Git Policy

- `personal/` 디렉토리는 `.gitignore`에서 `**/personal/` 규칙으로 무시됩니다.
- 즉, 개인 실험 코드는 `personal/`에 두는 것이 기본 정책입니다.
- `example/`는 공용 기준 예시이므로 함부로 개인 설정을 섞지 않는 것을 권장합니다.
- `account_info.py`, `secret.py` 및 token cache는 Git에서 제외됩니다. `.aiignore`도 실제 비밀 설정과 토큰 캐시를 AI 문맥에서 제외합니다.
- `.gitignore`는 Git만 제어합니다. workspace가 OneDrive에 있다면 secret.py가 클라우드 동기화되지 않도록 예외를 설정하거나 저장소를 로컬 전용 위치로 옮기세요.

---

## 3. 전체 작업 흐름 / Overall Workflow

실제 권장 순서는 아래와 같습니다.

1. `j3_back_test/phase02_backtest`에서 데이터 수집 + 백테스트
2. `j3_back_test/phase03_analysis`에서 결과 분석
3. `j3_back_test/phase03_analysis`에서 분석/차트 시각화
4. `j3_back_test/phase04_tuning`에서 파라미터 튜닝
5. `j5_trading/phase02_execution`에서 `paper` 모드 검증
6. 충분히 검증된 뒤 `live` 모드 전환

---

## 4. j3 백테스트 운영 매뉴얼 / j3 Backtest Manual

## 4.1 폴더 역할

`j3_back_test/phase02_backtest/example/macd_gradient_norm`에는 백테스트 핵심 흐름이 들어 있습니다.

주요 파일:

- `step01_config.py`: 기간, 계좌, 브로커, DB 설정
- `step02_collect_data.py`: 브로커에서 분봉 데이터를 수집하여 DB 저장
- `step03_01_strategy_choice.py`: 전략 조합(FusedStrategy) 정의
- `step03_02_params.py`: 전략 파라미터 설정
- `step04_run_backtest.py`: 실제 백테스트 실행

---

## 4.2 Step 1 - 백테스트 설정 / Configure Backtest

수정 파일:
- `j3_back_test/phase02_backtest/example/macd_gradient_norm/step01_config.py`

확인할 주요 항목:

### (1) 기간 설정
```python
start_time = '2025-10-01 00:00:00'
end_time = '2025-10-30 23:59:59'
```

### (2) 계좌 설정

```python
from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker

accounts = {
    '국내주식': {
        'market': 'KOSPI',
        'broker': KISBroker,
        'budget': 5_000_000,
        'buy_watch_tickers': ['005930', '000660'],
    },
}
```

여기서 조정하는 것:
- `market`
- `broker`
- `budget`
- `buy_watch_tickers`
- `sell_watch_tickers` (필요 시)

### (3) DB 설정
```python
DB_TYPE = 'sqlite'   # 또는 'mysql'
```

- 빠른 시작은 `sqlite` 권장
- SQLite DB는 `macd_gradient_norm/data/` 아래에 생성됩니다.

---

## 4.3 Step 2 - 데이터 수집 / Collect Market Data

실행 파일:
- `j3_back_test/phase02_backtest/example/macd_gradient_norm/step02_collect_data.py`

실행 명령:

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase02_backtest\example\macd_gradient_norm"
python step02_collect_data.py
```

이 스크립트는:
- `step01_config.py`의 `accounts`를 읽고
- 브로커를 생성하고
- 분봉 데이터를 모아서
- DB에 저장합니다.

성공 기준:
- 콘솔에 ` 데이터 수집 완료!`가 출력됨
- SQLite 사용 시 `data/backtest_example.db`가 생성됨

문제가 생기면 먼저 확인할 것:
- `j0_config/secret.py`가 존재하고 키 원문이 올바른지
- API 키/계좌 정보가 유효한지
- `DB_TYPE` 설정이 맞는지

---

## 4.4 Step 3 - 전략 구성 / Configure Strategy

전략 관련 파일:
- `j3_back_test/phase02_backtest/example/macd_gradient_norm/step03_01_strategy_choice.py`
- `j3_back_test/phase02_backtest/example/macd_gradient_norm/step03_02_params.py`

### `step03_01_strategy_choice.py`
이 파일은 여러 전략을 묶어 `FusedStrategy`로 조합합니다.

현재 구현된 핵심 개념:
- 전략 1: MACD Oscillator
- 전략 2: Gradient Change
- 융합 모드: `AND`, `OR`, `WEIGHTED`
- 포지션 사이징 포함

### `step03_02_params.py`
이 파일에서 실제 파라미터를 조정합니다.

예:
```python
params = {
    'ema_short': 12,
    'ema_long': 26,
    'signal_period': 9,
    'lookback': 10,
    'mode': 'WEIGHTED',
    'weights': [0.6, 0.4],
}
```

처음에는 다음 항목만 바꿔도 충분합니다.
- `ema_short`
- `ema_long`
- `signal_period`
- `lookback`
- `mode`
- `weights`
- `confidence_threshold`

---

## 4.5 Step 4 - 백테스트 실행 / Run Backtest

실행 파일:
- `j3_back_test/phase02_backtest/example/macd_gradient_norm/step04_run_backtest.py`

실행 명령:

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase02_backtest\example\macd_gradient_norm"
python step04_run_backtest.py
```

이 스크립트는:
- DB에서 데이터 로드
- 시간순 순회
- 전략 판단
- `TestBroker`로 매수/매도 시뮬레이션
- 결과 요약 출력

주요 출력 항목:
- 계좌별 초기 자산 / 최종 자산
- 수익률 (`return`)
- 거래 횟수 (`trades`)
- 승률 (`win_rate`)
- 수수료 (`total_fees`)
- 미청산 평가금액 (`total_unrealized`)

주의:
- 현재 `macd_gradient_norm` 스크립트는 **콘솔 출력 중심**입니다.
- 현재 `phase03_analysis/example/rebalancing_fixed_analysis`는 `rebalancing_fixed` 백테스트 manifest를 사용합니다.
- 따라서 MACD 결과를 이 분석 예제가 자동으로 읽지는 않습니다.

---

## 5. j3 분석 운영 매뉴얼 / j3 Analysis Manual

대상 폴더:
- `j3_back_test/phase03_analysis/example/rebalancing_fixed_analysis`

주요 파일:
- `step01_config.py`
- `step02_analyze.py`

### 5.1 설정 파일
수정 파일:
- `j3_back_test/phase03_analysis/example/rebalancing_fixed_analysis/step01_config.py`

기본 설정은 최신 백테스트 manifest 자동 감지입니다.

```python
USE_LATEST_MANIFEST = True
MANIFEST_PATH = BACKTEST_DIR / "data" / "tunning_results" / "latest_manifest.json"
OUTPUT_DIR = ANALYSIS_DIR / "analysis_results"
REPORT_NAME = "rebalancing_fixed_analysis"
```

자동 감지 모드에서는 CSV 경로를 직접 입력할 필요가 없습니다. 수동 CSV 경로를
사용하려면 `USE_LATEST_MANIFEST = False`로 바꾸고 경로를 지정하세요.

### 5.2 실행 명령

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase03_analysis\example\rebalancing_fixed_analysis"
python step02_analyze.py
```

### 5.3 현재 상태
현재 `step02_analyze.py`는 일부 분석 항목이 `TODO` 상태입니다.

즉,
- 거래 분석 일부는 동작
- 성과 리포트 / 리스크 분석은 확장 예정

따라서 이 단계는 **완성형 리포트 엔진**이라기보다,
분석 파이프라인의 기본 틀로 이해하는 것이 맞습니다.

---

## 6. j3 시각화 운영 매뉴얼 / j3 Visualization Manual (phase03_analysis 통합)

대상 폴더:
- `j3_back_test/phase03_analysis/example/rebalancing_fixed_analysis`

주요 파일:
- `step01_config.py`
- `step03_draw_chart.py`

### 6.1 설정 파일
수정 파일:
- `j3_back_test/phase03_analysis/example/rebalancing_fixed_analysis/step01_config.py`

`step01_config.py`는 공용 차트 옵션을 `base/step01_config.py`에서 상속하고,
예제별 manifest와 `OUTPUT_HTML = "rebalancing_fixed_chart.html"`을 설정합니다.
기본 차트 동작은 `AUTO_OPEN = True`입니다.

추가 옵션:
- `SHOW_BUY_SIGNALS`
- `SHOW_SELL_SIGNALS`
- `SHOW_MOVING_AVERAGE`
- `SHOW_VOLUME`
- `MA_PERIODS`
- `CHART_THEME`

### 6.2 실행 명령

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase03_analysis\example\rebalancing_fixed_analysis"
python step03_draw_chart.py
```

실행 결과:
- HTML 차트 생성
- `AUTO_OPEN = True`이면 브라우저 자동 실행

전제 조건:
- 설정된 `MANIFEST_PATH`가 존재해야 함 (수동 모드면 `BACKTEST_RESULT_CSV`가 필요)
- 파일에는 최소한 `Time`, `Open`, `High`, `Low`, `Close` 컬럼이 있어야 함
- 거래 로그를 쓰려면 `TRADE_LOG_CSV`도 맞는 형식이어야 함

---

## 7. 튜닝 운영 매뉴얼 / Tuning Manual (j3 phase04)

> 구 `j4_tuning/`은 `j3_back_test/phase04_tuning/`으로 흡수되었습니다. 세부 경로 매핑은 `docs/migration/j4_TO_j3_MIGRATION_GUIDE.md`를 참고하세요.

대상 폴더:
- `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning`

주요 파일:
- `step01_config.py`
- `step02_run_tuning.py`

### 7.1 `step01_config.py`의 역할
튜닝 방식과 trial 수, 학습·검증 기간, 누락 데이터 수집 여부를 설정합니다.
계좌별 상세 설정과 검증 데이터 주의사항은 해당 폴더의 `README.md`를 따릅니다.

### 7.2 실행 흐름
`step02_run_tuning.py`는 phase02의 `rebalancing_fixed` 설정과 공용 phase01 튜닝 도구를 사용합니다.
계좌별로 따로 튜닝하며, 학습 구간에서 선택한 파라미터를 검증 구간에서는 변경하지 않습니다.
결과는 `results/<study>_<timestamp>/` 아래에 저장됩니다.

Walk-forward 검증은 별도 진입점 `step03_walk_forward.py`에서 실행할 수 있습니다.

### 7.3 실행 명령

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase04_tuning\example\rebalancing_fixed_tunning"
python step02_run_tuning.py
```

Walk-forward를 별도로 실행하려면 같은 폴더에서 `python step03_walk_forward.py --trials 1`을 사용합니다.
처음에는 적은 trial 수로 실행해 동작과 산출물을 확인하고, 설정 의미 및 결과 독립성은
`j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning/README.md`를 확인하세요.

---

## 8. j5 실거래 운영 매뉴얼 / j5 Trading Manual

대상 폴더:
- `j5_trading/phase02_execution/example/macd_single`

주요 파일:
- `step01_config.py`
- `step02_strategy_choice.py`
- `step03_params.py`
- `step04_run_trading.py`

### 8.1 가장 중요한 원칙
처음에는 반드시:

- `EXECUTION_MODE = 'paper'`

로 시작하세요.

`live`는 충분한 검증 뒤에만 사용합니다.

### 8.2 단계별 확인 항목

- `step01_config.py`: 실행 모드, 시장/브로커, 리스크 설정
- `step02_strategy_choice.py`: 전략 선택/조합 옵션
- `step03_params.py`: 전략 파라미터, 포지션 사이징
- `step04_run_trading.py`: 실행 루프

핵심 설정:
```python
EXECUTION_MODE = 'paper'
tickers_block = {
    'KOSPI': ['005930', '000660']
}
CHECK_INTERVAL = 60
MAX_ORDER_AMOUNT = 500000
MAX_TRADES_PER_DAY = 100000
MAX_DAILY_LOSS = 500000
```

주요 설정 의미:
- `EXECUTION_MODE`: `paper` / `live`
- `tickers_block`: 감시 종목
- `STRATEGY_PARAMS`: 전략 파라미터
- `MIN_ORDER_AMOUNT`, `MAX_ORDER_AMOUNT`: 주문 금액 제한
- `CHECK_INTERVAL`: 반복 주기(초)
- `MAX_TRADES_PER_DAY`: 일일 거래 제한
- `MAX_DAILY_LOSS`: 일일 손실 제한
- `EMERGENCY_STOP_LOSS_RATE`: 긴급 손절 기준

### 8.3 실행 명령

```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j5_trading\phase02_execution\example\macd_single"
python step04_run_trading.py
```

실행 시 확인할 로그:
- 모드 (`paper` / `live`)
- 시장 목록
- 전략 이름
- 주문 상한
- 체크 주기
- 에러 연속 발생 횟수

중지 방법:
- `Ctrl + C`

### 8.4 안전 체크리스트

실거래 전 아래를 반드시 확인하세요.

- [ ] `EXECUTION_MODE`가 정말 `live`여야 하는가?
- [ ] API 키가 실전용인가, 모의용인가?
- [ ] `MAX_ORDER_AMOUNT`가 과도하지 않은가?
- [ ] `MAX_DAILY_LOSS`가 충분히 보수적인가?
- [ ] `CHECK_INTERVAL`이 너무 짧지 않은가?
- [ ] `tickers_block`이 실제 의도와 일치하는가?

---

## 9. 개인 작업 공간(`personal`) 운영 규칙 / Personal Workspace Rules

향후 `personal/`를 실제로 만들 때는 아래 원칙을 따르세요.

### 9.1 기본 원칙
- `personal/`는 대응 `example/`와 **같은 구조**를 유지합니다.
- 파일명도 가능하면 동일하게 유지합니다.
- 먼저 `example/`가 정상 동작하는지 확인한 뒤 `personal/`로 복제합니다.

### 9.2 권장 복제 방식
예를 들어 `j5_trading/phase02_execution/example/macd_single`을 개인화하려면:

- `macd_single/step01_config.py` → `personal/step01_config.py`
- `macd_single/step02_strategy_choice.py` → `personal/step02_strategy_choice.py`
- `macd_single/step03_params.py` → `personal/step03_params.py`
- `macd_single/step04_run_trading.py` → `personal/step04_run_trading.py`

같은 원칙을 적용할 때는 각 단계의 실제 `example/<workflow>/` 구조를 기준으로 복제합니다.

### 9.3 왜 이렇게 하는가?
이 방식의 장점은 아래와 같습니다.

- 공용 예시와 개인 작업본이 섞이지 않음
- Git 충돌 감소
- 사용자별 실험 자유도 증가
- 나중에 구조 자동화하기 쉬움

---

## 10. 추천 운영 순서 / Recommended Operation Order

처음 사용하는 사람에게는 아래 순서를 권장합니다.

### 입문 루트
1. `secret.py` 준비
2. `j3 step02` 데이터 수집
3. `j3 step02` 백테스트 실행
4. 결과 숫자 확인
5. 필요 시 `j3_back_test/phase04_tuning` 튜닝
6. `j5 paper` 모드 실행
7. 충분히 검증 후 `live` 고려

### 고급 루트
1. `example/` 동작 이해
2. 대응 `personal/` 생성
3. 개인 전략/개별 함수 수정
4. 재백테스트
5. 재튜닝
6. `paper` 장기 검증
7. `live` 전환

---

## 11. 문서 역할 분리 / Document Separation

- `AI_SPEC.md`: AI가 따라야 하는 코딩 규칙
- `HUMAN_GUIDE.md`: 사람이 따라야 하는 운영 절차

둘은 역할이 다릅니다.

- 규칙을 바꾸고 싶다면 `AI_SPEC.md`
- 운영 절차를 바꾸고 싶다면 `HUMAN_GUIDE.md`

를 먼저 수정하는 방식이 좋습니다.

---

## 12. 현재 문서의 한계 / Current Limitations

이 문서는 **현재 저장소 상태를 기준으로 최대한 정직하게** 작성되었습니다.

따라서 아래 항목은 아직 완전 자동화가 아닐 수 있습니다.

- `personal/` 전체 구조의 실제 생성 자동화
- 백테스트 결과 CSV 자동 저장 루틴
- `j3 step03` 분석 리포트의 완성도
- 전략별 `personal/` 실행 템플릿의 자동 생성

하지만 운영 기준은 이미 정할 수 있으므로,
이 문서는 **현재 실행 기준 + 향후 구조 원칙**을 함께 기록한 문서로 사용하면 됩니다.