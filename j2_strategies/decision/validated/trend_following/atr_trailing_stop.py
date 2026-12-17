"""
ATR Trailing Stop Strategy

아이디어:
- ATR(Average True Range) 기반으로 동적 추적 손절선을 설정
- 상승 추세: 종가가 trailing stop 위에 있으면 BUY
- 하락 추세: 종가가 trailing stop 아래에 있으면 SELL
- 추세 전환 시점을 포착하는 데 효과적

파라미터 (v2.0):
- atr_window: ATR 계산 기간 (기본 14)
- atr_mult: ATR 배수 (기본 3.0)

필요 데이터 길이: atr_window + 5
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


def compute_atr(df: pd.DataFrame, window: int) -> pd.Series:
    high = df['High']
    low = df['Low']
    close = df['Close']
    prev_close = close.shift(1)
    tr = pd.DataFrame({
        'h_l': high - low,
        'h_pc': (high - prev_close).abs(),
        'l_pc': (low - prev_close).abs(),
    }).max(axis=1)
    return tr.rolling(window=window).mean()


class ATRTrailingStopStrategy(StrategyBase):
    """
    ATR Trailing Stop 전략

    Wilder의 ATR을 사용한 동적 추적 손절선 전략.
    상승 추세에서는 trailing stop이 가격 아래에서 따라가며,
    가격이 trailing stop을 하향 돌파하면 추세 전환으로 판단.
    """
    DEFAULT_PARAMS = {
        'atr_window': 14,
        'atr_mult': 3.0,
    }

    PARAM_SCHEMA = {
        'atr_window': {'type': int, 'min': 5, 'max': 200},
        'atr_mult': {'type': (int, float), 'min': 1.0, 'max': 10.0},
    }

    PARAM_MAP = {
        'param1': 'atr_window',
        'param2': 'atr_mult',
    }

    PARAM_DESCRIPTIONS = {
        'atr_window': 'ATR 계산 기간 (일반적으로 14)',
        'atr_mult': 'ATR 배수 (3.0 = 보수적, 1.5 = 공격적)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.atr_window + 5

    def _compute_trailing_stop(self, df: pd.DataFrame) -> pd.Series:
        """ATR 기반 Trailing Stop 계산"""
        atr = compute_atr(df, self.atr_window)
        close = df['Close']

        trail = pd.Series(index=df.index, dtype=float)
        trend = pd.Series(index=df.index, dtype=int)  # 1=up, -1=down

        # 초기값
        first_valid = atr.first_valid_index()
        if first_valid is None:
            return trail

        idx = df.index.get_loc(first_valid)
        trail.iloc[idx] = close.iloc[idx] - self.atr_mult * atr.iloc[idx]
        trend.iloc[idx] = 1

        for i in range(idx + 1, len(df)):
            a = atr.iloc[i]
            c = close.iloc[i]
            prev_trail = trail.iloc[i - 1]
            prev_trend = trend.iloc[i - 1]

            if pd.isna(a) or pd.isna(prev_trail):
                continue

            up_stop = c - self.atr_mult * a
            down_stop = c + self.atr_mult * a

            if prev_trend == 1:
                # 상승 추세: stop은 올라가기만 함
                trail.iloc[i] = max(up_stop, prev_trail)
                trend.iloc[i] = 1 if c > trail.iloc[i] else -1
            else:
                # 하락 추세: stop은 내려가기만 함
                trail.iloc[i] = min(down_stop, prev_trail)
                trend.iloc[i] = -1 if c < trail.iloc[i] else 1

        return trail, trend

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        trail, trend = self._compute_trailing_stop(df)

        trail.dropna(inplace=True)
        if trail.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='Trailing Stop 계산 불가')

        close = df['Close'].iloc[-1]
        trail_last = trail.iloc[-1]
        trend_last = trend.iloc[-1]
        trend_prev = trend.iloc[-2] if len(trend.dropna()) >= 2 else trend_last
        atr_last = compute_atr(df, self.atr_window).iloc[-1]

        # 추세 전환: 하락 → 상승 (매수)
        if trend_last == 1 and trend_prev == -1:
            confidence = min(abs(close - trail_last) / max(atr_last, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='ATR Trailing Stop 상향 전환 (매수)',
                metadata={'trailing_stop': float(trail_last), 'atr': float(atr_last), 'trend': 'up'}
            )

        # 추세 전환: 상승 → 하락 (매도)
        if trend_last == -1 and trend_prev == 1:
            confidence = min(abs(close - trail_last) / max(atr_last, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='ATR Trailing Stop 하향 전환 (매도)',
                metadata={'trailing_stop': float(trail_last), 'atr': float(atr_last), 'trend': 'down'}
            )

        # 추세 유지
        trend_str = '상승' if trend_last == 1 else '하락'
        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason=f'{trend_str} 추세 유지 (Trailing Stop: {trail_last:.2f})',
            metadata={'trailing_stop': float(trail_last), 'atr': float(atr_last), 'trend': trend_str}
        )


if __name__ == '__main__':
    import numpy as np
    dates = pd.date_range('2024-01-01', periods=150, freq='D')
    prices = np.cumsum(np.random.randn(150)) + 100
    df = pd.DataFrame({
        'Close': prices, 'Open': prices * 0.995,
        'High': prices * 1.01, 'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=150)
    }, index=dates)
    strat = ATRTrailingStopStrategy()
    print(strat.generate_signal(df))
