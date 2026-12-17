# Technical Indicators Strategies

현재 `j2_strategy/decision/validated/technical_indicators/`에 있는 실제 전략 기준 문서입니다.

## 전략 목록 (현재 코드 기준)

- `macd_oscillator.py` -> `MACDOscillatorStrategy`
- `money_flow_index.py` -> `MoneyFlowIndexStrategy`
- `volume_profile.py` -> `VolumeProfileStrategy`
- `granville_law.py` -> `GranvilleLawStrategy`

> 참고: 이 디렉토리에는 `moving_average_cross.py`가 없습니다.

## 사용 예시

```python
from j2_strategy.decision.validated.technical_indicators import (
    MACDOscillatorStrategy,
    MoneyFlowIndexStrategy,
    VolumeProfileStrategy,
    GranvilleLawStrategy,
)

strategy = MACDOscillatorStrategy(ema_short=12, ema_long=26, signal_period=9, lookback=10)
signal = strategy.generate_signal(data_df)

if signal.is_buy():
    print("BUY", signal.confidence, signal.reason)
elif signal.is_sell():
    print("SELL", signal.confidence, signal.reason)
else:
    print("HOLD", signal.reason)
```

## 계약/주의사항

- 입력 데이터는 `AI_SPEC.md`의 OHLCV 계약(`Open, High, Low, Close, Volume`, index name `Time`)을 따릅니다.
- 모든 전략은 `Signal` 객체를 반환합니다.
- 튜닝/백테스트 진입점은 `j3_back_test/README.md`를 따르세요.

## 관련 문서

- `j2_strategy/README.md`
- `j2_strategy/SIGNAL.md`
- `j3_back_test/README.md`

