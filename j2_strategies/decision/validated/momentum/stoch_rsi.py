"""
Stochastic RSI Strategy

아이디어:
- RSI를 다시 스토캐스틱으로 변환하여 과매수/과매도 구간을 정밀 탐지
- %K, %D 교차 및 기준선(20/80) 활용

파라미터 (v2.0):
- rsi_window: RSI 기간 (기본 14)
- stoch_window: 스토캐스틱 변환 기간 (기본 14)
- smooth_k: %K 이동평균 (기본 3)
- smooth_d: %D 이동평균 (기본 3)
- oversold: 과매도 기준 (기본 20)
- overbought: 과매수 기준 (기본 80)

필요 데이터 길이: rsi_window + stoch_window + max(smooth_k, smooth_d)
"""
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


def compute_rsi(series: pd.Series, window: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=window).mean()
    avg_loss = loss.rolling(window=window).mean()
    rs = avg_gain / (avg_loss + 1e-8)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def compute_stoch_rsi(rsi: pd.Series, window: int, smooth_k: int, smooth_d: int):
    min_rsi = rsi.rolling(window=window).min()
    max_rsi = rsi.rolling(window=window).max()
    stoch_rsi = (rsi - min_rsi) / (max_rsi - min_rsi + 1e-8) * 100
    k = stoch_rsi.rolling(window=smooth_k).mean()
    d = k.rolling(window=smooth_d).mean()
    return k, d


class StochasticRSIStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'rsi_window': 14,
        'stoch_window': 14,
        'smooth_k': 3,
        'smooth_d': 3,
        'oversold': 20,
        'overbought': 80,
    }

    PARAM_SCHEMA = {
        'rsi_window': {'type': int, 'min': 5, 'max': 100},
        'stoch_window': {'type': int, 'min': 5, 'max': 100},
        'smooth_k': {'type': int, 'min': 1, 'max': 20},
        'smooth_d': {'type': int, 'min': 1, 'max': 20},
        'oversold': {'type': (int, float), 'min': 1, 'max': 50},
        'overbought': {'type': (int, float), 'min': 50, 'max': 99},
    }

    PARAM_MAP = {
        'param1': 'rsi_window',
        'param2': 'stoch_window',
        'param3': 'oversold',
        'param4': 'overbought',
    }

    PARAM_DESCRIPTIONS = {
        'rsi_window': 'RSI 계산 기간',
        'stoch_window': '스토캐스틱 변환 기간',
        'smooth_k': '%K 이동평균',
        'smooth_d': '%D 이동평균',
        'oversold': '과매도 기준',
        'overbought': '과매수 기준',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.rsi_window + self.stoch_window + max(self.smooth_k, self.smooth_d)

    def validate_params(self):
        if self.oversold >= self.overbought:
            raise ValueError('oversold는 overbought보다 작아야 합니다')

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        df['rsi'] = compute_rsi(df['Close'], self.rsi_window)
        df['%K'], df['%D'] = compute_stoch_rsi(df['rsi'], self.stoch_window, self.smooth_k, self.smooth_d)
        df.dropna(inplace=True)
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='StochRSI 계산 불가')

        k = df['%K'].iloc[-1]
        d = df['%D'].iloc[-1]

        # 골든크로스 + 과매도
        if d < self.oversold and k > d:
            confidence = min((self.oversold - d) / self.oversold, 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='StochRSI 골든크로스 + 과매도',
                metadata={'k': float(k), 'd': float(d)}
            )

        # 데드크로스 + 과매수
        if d > self.overbought and k < d:
            confidence = min((d - self.overbought) / (100 - self.overbought), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='StochRSI 데드크로스 + 과매수',
                metadata={'k': float(k), 'd': float(d)}
            )

        return Signal(SignalType.HOLD, confidence=0.0, reason='조건 미충족', metadata={'k': float(k), 'd': float(d)})


if __name__ == '__main__':
    dates = pd.date_range('2024-01-01', periods=150, freq='D')
    prices = np.cumsum(np.random.randn(150)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=150)
    }, index=dates)

    strat = StochasticRSIStrategy()
    print(strat.generate_signal(df))

