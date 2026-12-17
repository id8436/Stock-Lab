"""
RSI + Moving Average Confluence Strategy

핵심 아이디어:
- RSI로 과매수/과매도 판단 + 이동평균선 방향 확인
- 추세와 모멘텀이 동시에 맞을 때만 진입 (필터링 강화)

파라미터 (v2.0 Schema 기반):
- rsi_window: RSI 기간 (기본 14)
- oversold: 과매도 기준 (기본 30)
- overbought: 과매수 기준 (기본 70)
- ma_window: 추세 확인용 이동평균 기간 (기본 20)

필요 데이터 길이: max(rsi_window, ma_window) + 2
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


class RSIMovingAverageConfluenceStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'rsi_window': 14,
        'oversold': 30,
        'overbought': 70,
        'ma_window': 20,
    }

    PARAM_SCHEMA = {
        'rsi_window': {'type': int, 'min': 5, 'max': 100},
        'oversold': {'type': (int, float), 'min': 5, 'max': 50},
        'overbought': {'type': (int, float), 'min': 50, 'max': 95},
        'ma_window': {'type': int, 'min': 5, 'max': 200},
    }

    PARAM_MAP = {
        'param1': 'rsi_window',
        'param2': 'oversold',
        'param3': 'overbought',
        'param4': 'ma_window',
    }

    PARAM_DESCRIPTIONS = {
        'rsi_window': 'RSI 계산 기간',
        'oversold': '과매도 기준',
        'overbought': '과매수 기준',
        'ma_window': '추세 확인 이동평균 기간',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return max(self.rsi_window, self.ma_window) + 2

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
        df['ma'] = df['Close'].rolling(window=self.ma_window).mean()
        df.dropna(inplace=True)
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='RSI/MA 계산 불가')

        close = df['Close'].iloc[-1]
        rsi = df['rsi'].iloc[-1]
        ma = df['ma'].iloc[-1]

        # 매수: 과매도 + 종가가 이동평균 위로 (추세 상향 확인)
        if rsi < self.oversold and close > ma:
            confidence = min((self.oversold - rsi) / self.oversold, 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='RSI 과매도 + MA 상향',
                metadata={'rsi': float(rsi), 'ma': float(ma)}
            )

        # 매도: 과매수 + 종가가 이동평균 아래 (추세 하향 확인)
        if rsi > self.overbought and close < ma:
            confidence = min((rsi - self.overbought) / (100 - self.overbought), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='RSI 과매수 + MA 하향',
                metadata={'rsi': float(rsi), 'ma': float(ma)}
            )

        return Signal(SignalType.HOLD, confidence=0.0, reason='조건 미충족', metadata={'rsi': float(rsi), 'ma': float(ma)})


if __name__ == '__main__':
    # 스모크 테스트
    dates = pd.date_range('2024-01-01', periods=120, freq='D')
    prices = np.cumsum(np.random.randn(120)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=120)
    }, index=dates)

    strat = RSIMovingAverageConfluenceStrategy()
    sig = strat.generate_signal(df)
    print(sig)

