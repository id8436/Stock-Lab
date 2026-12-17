"""
실험용: 듀얼 모멘텀 전략

현재 StrategyBase 계약에 맞춰 단일 OHLCV 데이터 기준으로 동작하도록 조정됨.
"""
from j2_strategy.decision.base import (
    StrategyBase,
    Signal,
    SignalType,
    create_buy_signal,
    create_sell_signal,
    create_hold_signal,
)
import pandas as pd


class DualMomentum(StrategyBase):
    """
    듀얼 모멘텀 전략 (실험용)

    - 상대/절대 모멘텀 개념을 단일 시계열로 축소 적용
    - 입력 OHLCV 데이터를 기반으로 모멘텀 방향 판단
    """

    DEFAULT_PARAMS = {
        'lookback_period': 12,
        'hold_period': 1,
    }

    PARAM_SCHEMA = {
        'lookback_period': {'type': int, 'min': 1, 'max': 240},
        'hold_period': {'type': int, 'min': 1, 'max': 60},
    }

    PARAM_MAP = {
        'param1': 'lookback_period',
        'param2': 'hold_period',
    }

    def __init__(self, universe=None, lookback_period=12, hold_period=1, **kwargs):
        super().__init__(**kwargs)
        self.universe = universe
        self.lookback_period = lookback_period
        self.hold_period = hold_period

    def get_required_data_length(self) -> int:
        return max(self.lookback_period, self.hold_period, 1)

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        if data_df is None or data_df.empty or len(data_df) < self.lookback_period:
            return create_hold_signal(reason="데이터 부족")

        try:
            close = data_df['Close']
            momentum = close.iloc[-1] / close.iloc[-self.lookback_period] - 1

            if momentum > 0:
                return create_buy_signal(
                    confidence=min(abs(momentum), 1.0),
                    reason=f"상승 모멘텀 {momentum:.3f}",
                    momentum=momentum,
                )
            elif momentum < 0:
                return create_sell_signal(
                    confidence=min(abs(momentum), 1.0),
                    reason=f"하락 모멘텀 {momentum:.3f}",
                    momentum=momentum,
                )
            return create_hold_signal(reason="모멘텀 0에 가까움")
        except Exception as e:
            return create_hold_signal(reason=f"DualMomentum 오류: {e}")