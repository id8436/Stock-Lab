# j2_strategy - 판단 로직 (전략) 폴더 설명

## 이 폴더의 역할

> **"지금 사야 하는가? 얼마나 사야 하는가?"** 를 결정하는 로직을 모아둔 곳입니다.

백테스트(`j3_back_test`)나 실거래(`j5_trading`)에서 데이터를 받으면,  
여기 있는 전략들이 **매수/매도/홀드 신호(Signal)** 를 반환합니다.

---

## 시그널(Signal)이란?

전략이 데이터를 분석한 뒤 내놓는 **결론 객체**입니다.

```
"지금 이 종목, 매수해야 해 (신뢰도 75%, 목표가 95,000원)"
```

이 정보를 담는 구조가 `Signal` 클래스입니다. (`decision/base/signal.py`)

### Signal 구조

| 필드 | 타입 | 설명 |
|------|------|------|
| `signal_type` | `SignalType` | 신호 종류: `BUY / SELL / HOLD / STRONG_BUY / STRONG_SELL` |
| `target_price` | `float` | 목표 가격 (매수 시 기준가) |
| `stop_loss` | `float` | 손절 가격 |
| `confidence` | `float` | 신뢰도 (0.0 ~ 1.0) |
| `reason` | `str` | 신호 발생 이유 (디버깅용) |
| `metadata` | `dict` | 추가 정보 (전략마다 다름) |

### 신호 타입 한눈에 보기

```
BUY         → 일반 매수
STRONG_BUY  → 강한 매수 (더 확신이 있을 때)
SELL        → 일반 매도
STRONG_SELL → 강한 매도
HOLD        → 아무것도 하지 않음 (관망)
```

### 신호 확인 메서드

```python
signal.is_buy()   # BUY 또는 STRONG_BUY이면 True
signal.is_sell()  # SELL 또는 STRONG_SELL이면 True
signal.is_hold()  # HOLD이면 True
```

### 신호 생성 예시

```python
from j2_strategy.decision.base.signal import create_buy_signal, create_sell_signal, create_hold_signal

# 매수 신호
signal = create_buy_signal(target_price=95000, confidence=0.75, reason="MACD 골든크로스")

# 매도 신호
signal = create_sell_signal(confidence=0.6, reason="RSI 과매수")

# 홀드 (조건 미충족)
signal = create_hold_signal(reason="신호 없음")
```

---

## 폴더 구조

```
j2_strategy/
├── decision/
│   ├── base/                      # 핵심 베이스 클래스
│   │   ├── signal.py              ← Signal 클래스 정의 (매우 중요!)
│   │   └── strategy_base.py       ← 모든 전략이 상속하는 베이스
│
│   ├── validated/                 # 검증 완료된 전략들 (실제 사용)
│   │   ├── trend_following/       # 추세 추종
│   │   ├── momentum/              # 모멘텀
│   │   ├── volatility/            # 변동성 돌파
│   │   ├── mean_reversion/        # 평균 회귀
│   │   └── technical_indicators/  # 보조지표
│   ├── experimental/              # 실험 중인 전략 (사용 주의)
│   └── archived/                  # 레거시 참고 전략
│
├── position_sizing_strategy/      # 포지션 크기 결정 (얼마나 살 것인가?)
│   ├── confidence_based.py        ← 신뢰도 비례 투자
│   ├── fixed_amount.py            ← 고정 금액 투자
│   ├── fixed_ratio.py             ← 고정 비율 투자
│   ├── kelly_criterion.py         ← 켈리 공식
│   ├── volatility_adjusted.py     ← 변동성 조정
│   └── risk_parity.py             ← 리스크 균등 배분
│
├── rebalancing_strategy/          # 전체 포트폴리오 목표 비중 결정
│   ├── base_rebalancing.py        ← 주문 계획/트리거 공용 계약
│   └── threshold_rebalancing.py   ← 시간·괴리율 기반 리밸런싱
│
```

---

## 전략 사용 흐름

```
데이터(DataFrame)
      ↓
  전략.generate_signal(data_df)
      ↓
  Signal 객체 반환
      ↓
  signal.is_buy() → True면 매수 결정
      ↓
  포지션 크기 결정 (position_sizing_strategy)
      ↓
  실제 매수 금액/수량 확정
```

---

## decision/validated 전략 카탈로그

### 📈 추세 추종 (trend_following)
| 파일 | 설명 |
|------|------|
| `moving_average.py` | 이동평균 크로스오버 (골든크로스/데드크로스) |
| `atr_trailing_stop.py` | ATR 기반 추적 손절 전략 |
| `donchian_channel.py` | 돈치안 채널 돌파 전략 |
| `ichimoku_cloud.py` | 일목균형표 기반 추세 전략 |
| `parabolic_sar.py` | Parabolic SAR 기반 추세 전략 |
| `supertrend.py` | 슈퍼트렌드 지표 기반 전략 |

### ⚡ 모멘텀 (momentum)
| 파일 | 설명 |
|------|------|
| `rsi_momentum.py` | RSI 과매도 구간에서 매수 신호 |
| `rsi_ma_confluence.py` | RSI + 이동평균 조합 |
| `stoch_rsi.py` | 스토캐스틱 RSI |
| `williams_r.py` | Williams %R 기반 모멘텀 |

### 🌊 변동성 (volatility)
| 파일 | 설명 |
|------|------|
| `bollinger_breakout.py` | 볼린저 밴드 상단 돌파 시 매수 |
| `keltner_channel.py` | 켈트너 채널 돌파 전략 |

### 🔄 평균 회귀 (mean_reversion)
| 파일 | 설명 |
|------|------|
| `bollinger_band.py` | 볼린저 밴드 하단 이탈 시 반등 기대 매수 |
| `fixed_target.py` | 고정 목표가 기반 평균회귀 |

### 📊 보조지표 (technical_indicators)
| 파일 | 설명 |
|------|------|
| `macd_oscillator.py` | MACD 크로스오버 기반 매수/매도 신호 |
| `granville_law.py` | 그랜빌 법칙 기반 신호 |
| `money_flow_index.py` | 자금 흐름 지수 |
| `volume_profile.py` | 거래량 프로파일 |

### ⏱ 시장 타이밍 (experimental)
| 파일 | 설명 |
|------|------|
| `macd_market_timing.py` | MACD 기반 시장 진입 타이밍 |
| `moving_average_market_timing.py` | 이동평균 기반 타이밍 |
| `rsi_market_timing.py` | RSI 기반 타이밍 |

> 시장 타이밍 전략은 현재 `decision/experimental/`에 있습니다.

---

## 전략 직접 사용 예시

```python
import pandas as pd
from j2_strategy.decision.validated.momentum.rsi_momentum import RSIMomentumStrategy

# 전략 인스턴스 생성
strategy = RSIMomentumStrategy(period=14, oversold=30, overbought=70)

# 데이터로 신호 생성 (data_df는 OHLCV DataFrame)
signal = strategy.generate_signal(data_df)

# 신호 확인
if signal.is_buy():
    print(f"매수! 목표가: {signal.target_price}, 신뢰도: {signal.confidence:.2f}")
elif signal.is_sell():
    print(f"매도! 이유: {signal.reason}")
else:
    print("홀드")
```

---

## 포지션 크기 결정 (position_sizing_strategy)

전략이 "지금 매수해야 해"를 결정했다면,  
포지션 크기 전략은 **"그래서 얼마어치 살 것인가?"** 를 결정합니다.

### 가장 자주 쓰는 ConfidenceBasedSizer

```python
from j2_strategy.position_sizing_strategy.confidence_based import ConfidenceBasedSizer

sizer = ConfidenceBasedSizer(params={
    'min_ratio': 0.01,        # 최소 1% 투자
    'max_ratio': 0.1,         # 최대 10% 투자
    'confidence_threshold': 0.3  # 신뢰도 0.3 미만은 투자 안 함
})

position = sizer.calculate(
    signal_confidence=0.75,     # 전략에서 받은 신뢰도
    available_cash=1_000_000,   # 현재 가용 자금
    current_price=95_000        # 현재 종목 가격
)

print(position.amount)    # 투자 금액 (예: 75,000원)
print(position.ratio)     # 투자 비율 (예: 0.075 = 7.5%)
print(position.quantity)  # 매수 수량 (예: 0.789...)
```

### 신뢰도 → 투자 비율 계산 원리 (ConfidenceBasedSizer)

```
신뢰도 < threshold(0.3)  → 투자 안 함 (0%)
신뢰도 = 0.3             → min_ratio(1%) 투자
신뢰도 = 1.0             → max_ratio(10%) 투자
그 사이는 비례 배분
```

---

## 새 전략 만들기

1. `decision/validated/` 하위 적절한 카테고리 폴더에 파일 생성
2. `StrategyBase` 상속
3. `generate_signal(data_df)` 구현 → `Signal` 반환

```python
from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import create_buy_signal, create_hold_signal


class MyStrategy(StrategyBase):
    DEFAULT_PARAMS = {'window': 20, 'threshold': 0.02}

    def generate_signal(self, data_df) -> 'Signal':
        # 데이터 분석 로직
        close = data_df['Close']

        if close.iloc[-1] > close.rolling(self.params['window']).mean().iloc[-1]:
            return create_buy_signal(
                target_price=close.iloc[-1],
                confidence=0.7,
                reason="현재가 > 이동평균"
            )

        return create_hold_signal(reason="조건 미충족")
```

---

## decision/experimental 폴더

아직 검증이 덜 된 실험적 전략들이 있습니다.  
백테스트 성능이 확인되면 `decision/validated/`로 이동합니다.  
**실거래에는 사용하지 마세요.**
