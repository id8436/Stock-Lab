"""
Donchian Channel Breakout Strategy

아이디어 (Turtle Rules 축약):
- N일 최고가 돌파 → 상승 추세 진입 (매수)
- N일 최저가 이탈 → 하락 추세 진입 (매도)
- 짧은 기간의 반대 채널 이탈로 청산(옵션)

파라미터 (v2.0):
- breakout_window: 돌파 감지 기간 (기본 20)
- exit_window: 청산용 짧은 채널 기간 (기본 10)

필요 데이터 길이: max(breakout_window, exit_window) + 2
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class DonchianChannelBreakoutStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'breakout_window': 20,
        'exit_window': 10,
    }

    PARAM_SCHEMA = {
        'breakout_window': {'type': int, 'min': 5, 'max': 200},
        'exit_window': {'type': int, 'min': 3, 'max': 100},
    }

    PARAM_MAP = {
        'param1': 'breakout_window',
        'param2': 'exit_window',
    }

    PARAM_DESCRIPTIONS = {
        'breakout_window': '돌파 감지 기간',
        'exit_window': '청산용 짧은 채널 기간',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return max(self.breakout_window, self.exit_window) + 2

    def validate_params(self):
        if self.exit_window >= self.breakout_window:
            raise ValueError('exit_window는 breakout_window보다 짧아야 합니다')

    def _channel(self, series: pd.Series, window: int) -> tuple[float, float]:
        recent = series.iloc[-window:]
        return recent.max(), recent.min()

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df
        high_breakout, low_breakout = self._channel(df['High'], self.breakout_window)
        high_exit, low_exit = self._channel(df['High'], self.exit_window)
        low_exit_channel = self._channel(df['Low'], self.exit_window)[1]
        close = df['Close'].iloc[-1]

        # 매수: 돌파 채널 상단 돌파
        if close > high_breakout:
            confidence = min((close - high_breakout) / max(high_breakout, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason='상단 채널 돌파 (상승 추세)',
                metadata={
                    'breakout_high': float(high_breakout),
                    'exit_low': float(low_exit_channel),
                }
            )

        # 매도: 돌파 채널 하단 이탈
        if close < low_breakout:
            confidence = min((low_breakout - close) / max(low_breakout, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='하단 채널 이탈 (하락 추세)',
                metadata={
                    'breakout_low': float(low_breakout),
                    'exit_high': float(high_exit),
                }
            )

        # 청산/홀드: 짧은 채널 활용 (참고용)
        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason='채널 내 대기',
            metadata={
                'breakout_high': float(high_breakout),
                'breakout_low': float(low_breakout),
                'exit_high': float(high_exit),
                'exit_low': float(low_exit_channel),
            }
        )


if __name__ == '__main__':
    import numpy as np
    import pandas as pd

    dates = pd.date_range('2024-01-01', periods=150, freq='D')
    prices = np.cumsum(np.random.randn(150)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=150)
    }, index=dates)

    strat = DonchianChannelBreakoutStrategy()
    print(strat.generate_signal(df))

