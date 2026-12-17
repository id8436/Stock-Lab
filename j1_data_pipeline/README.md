# j1_data_pipeline — 시장 데이터 파이프라인

> 상위 규약: [`../AI_SPEC.md`](../AI_SPEC.md) §2.1, §3.1

브로커 API에서 OHLCV 데이터를 수집·정규화하여 상위 레이어(j2/j3/j5)에 제공하는 라이브러리성 레이어입니다. 독립 실행 스크립트(`stepNN_*.py`)는 없으며, 각 브로커의 `client.py`를 import해서 사용합니다.

---

## 디렉토리 구조

```
j1_data_pipeline/
├── phase00_trading_engine/     # 브로커 클라이언트 (AI_SPEC §2.1)
│   ├── core/                   # BrokerBase (추상 클래스)
│   ├── bithumb/api2_1_0/client.py
│   ├── KIS/client.py           # 국내주식
│   ├── KIS/overseas_client.py  # 해외주식
│   └── yfinance/client.py      # yfinance 래퍼
├── phase01_get_origin_data/    # 시장 메타정보
├── phase02_preprocessing/      # 정규화·전처리
├── (phase03 예약)              # 현재 미사용
└── phase04_ticker_filter/      # 시가총액 등 종목 필터
```

> phase03은 예약 번호이며 현재 비어있습니다. phase 번호 갭은 AI_SPEC §5의 `phaseNN` 규약을 충족합니다.

---

## 브로커 데이터 계약 (AI_SPEC §3.1)

모든 브로커 `client.py`의 `get_minute_candles(...)`는 다음 규격 DataFrame을 반환해야 합니다.

| 항목 | 규격 |
|---|---|
| 컬럼 | `Open`, `High`, `Low`, `Close`, `Volume` (정확한 대소문자) |
| 인덱스 | datetime-like (pd.to_datetime 호환) |
| 인덱스 이름 | `Time` |
| 분봉 시간 포맷 | `YYYY-MM-DD HH:MM:SS` (권장) |

검증 스니펫:

```python
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbClient

bc = BithumbClient()
df = bc.get_minute_candles('BTC', timeframe='1m', count=10)
assert list(df.columns) == ['Open', 'High', 'Low', 'Close', 'Volume']
assert df.index.name == 'Time'
```

---

## 브로커별 사용 예

### Bithumb (암호화폐)

```python
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbClient

client = BithumbClient()
df = client.get_minute_candles(ticker='BTC', timeframe='1m', count=200)
```

### KIS — 국내주식

```python
from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker

client = KISBroker()
df = client.get_minute_candles(ticker='005930', timeframe='1m', count=120)
```

### yfinance (해외·테스트용)

```python
from j1_data_pipeline.phase01_trading_engine.yfinance.client import YFinanceClient

client = YFinanceClient()
df = client.get_minute_candles(ticker='AAPL', timeframe='1m')
```

모든 브로커는 `BrokerBase`를 상속하며 공통 메서드(`get_balance`, `market_buy/sell`, `limit_buy/sell`, `get_ticker_info`)를 제공합니다.

---

## 주의사항

- Store raw API keys in Git-ignored `j0_config/secret.py`; map the required constants per account in local `j0_config/account_info.py`. See `j0_config/README.md`. Git ignore does not disable OneDrive synchronization.
- 분봉 DB 스키마의 기간 조회 키는 반드시 `Time` 컬럼이어야 합니다 (AI_SPEC §3.1).

