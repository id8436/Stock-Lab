# Signal — 전략 신호란 무엇인가?

> 파일 위치: `j2_strategy/decision/base/signal.py`

---

## 한 줄 요약

**Signal = 전략이 내린 판단 결과물**

전략(`generate_signal`)이 데이터를 분석한 뒤 "지금 사야 해 / 팔아야 해 / 기다려"를
하나의 객체로 포장해서 돌려주는 것이 Signal이다.

```
캔들 데이터 (DataFrame)
        ↓
  strategy.generate_signal()
        ↓
      Signal  ← 여기
        ↓
  백테스트(j3) / 실거래(j5)
```

---

## Signal 필드

| 필드 | 타입 | 설명 | 예시 |
|------|------|------|------|
| `signal_type` | `SignalType` | 핵심 판단: 사 / 팔 / 기다려 | `SignalType.BUY` |
| `target_price` | `float \| None` | 목표가 (매수 시, 여기까지 오르길 기대) | `102_000.0` |
| `stop_loss` | `float \| None` | 손절가 (이 가격 이하면 포기) | `97_000.0` |
| `confidence` | `float` | 신호 신뢰도 `0.0 ~ 1.0` | `0.75` |
| `reason` | `str` | 왜 이 신호인지 (로그/디버깅용) | `"RSI 과매도 반등"` |
| `metadata` | `dict \| None` | 그 외 전략별 부가 정보 | `{"rsi": 28.3}` |

---

## SignalType — 5가지 신호 타입

```python
SignalType.BUY          # 매수
SignalType.SELL         # 매도
SignalType.HOLD         # 대기 (아무것도 안 함)
SignalType.STRONG_BUY   # 강한 매수 (확신이 높을 때)
SignalType.STRONG_SELL  # 강한 매도 (확신이 높을 때)
```

> `BUY`와 `STRONG_BUY` 둘 다 `.is_buy() == True`  
> `SELL`과 `STRONG_SELL` 둘 다 `.is_sell() == True`

---

## 신호 만드는 법 — 팩토리 함수 (권장)

직접 `Signal(...)` 객체를 만들 수도 있지만, 아래 함수를 쓰는 것이 간편하다.

```python
from j2_strategy.decision.base import create_buy_signal, create_sell_signal, create_hold_signal

# 매수 신호
signal = create_buy_signal(
    target_price=102_000,  # 목표가 (선택)
    confidence=0.75,  # 신뢰도 0~1 (기본값 0.5)
    reason="RSI 과매도 반등",
    rsi=28.3  # 추가 정보 → metadata에 저장됨
)

# 매도 신호
signal = create_sell_signal(
    confidence=0.8,
    reason="RSI 과매수 도달"
)

# 대기 신호 (조건 미충족)
signal = create_hold_signal(reason="데이터 부족")
```

---

## 신호 확인하는 법

```python
if signal.is_buy():
    print("매수!", signal.target_price)

if signal.is_sell():
    print("매도!")

if signal.is_hold():
    print("대기")

# 신뢰도 기준으로 필터링
if signal.is_buy() and signal.confidence >= 0.7:
    print("충분히 믿을 수 있는 매수 신호")
```

---

## 전략에서 실제로 쓰이는 패턴

```python
def generate_signal(self, data_df, restore_info=None) -> Signal:

    # 1. 데이터 충분한지 확인
    if len(data_df) < self.get_required_data_length():
        return create_hold_signal(reason="데이터 부족")  # ← HOLD 반환

    # 2. 지표 계산
    rsi = self.calculate_rsi(data_df["Close"])
    current_rsi = rsi.iloc[-1]
    prev_rsi    = rsi.iloc[-2]

    # 3. 조건 판단 → 신호 반환
    if prev_rsi < self.oversold and current_rsi >= self.oversold:
        return create_buy_signal(                        # ← BUY 반환
            target_price=data_df["Close"].iloc[-1] * (1 + self.target_price_ratio),
            confidence=0.7,
            reason=f"RSI 과매도 반등 ({current_rsi:.1f})"
        )

    if prev_rsi > self.overbought and current_rsi <= self.overbought:
        return create_sell_signal(                       # ← SELL 반환
            confidence=0.7,
            reason=f"RSI 과매수 하락 ({current_rsi:.1f})"
        )

    return create_hold_signal(reason="RSI 중립 구간")   # ← 조건 없으면 HOLD
```

---

## 요약

```
Signal
├── signal_type  → 핵심: BUY / SELL / HOLD / STRONG_BUY / STRONG_SELL
├── target_price → "여기까지 오르면 팔겠다" (매수 시 설정)
├── stop_loss    → "여기까지 떨어지면 포기" (손절 기준)
├── confidence   → 이 신호를 얼마나 믿을 수 있는가 (0~1)
├── reason       → 왜 이 신호인지 (로그용)
└── metadata     → 그 외 부가 정보 (RSI 값, 거래량 등)
```

전략은 무조건 Signal을 반환해야 하고,
Signal을 받은 쪽(백테스트/실거래)이 실제 주문을 낼지 말지를 결정한다.
