"""
추세 추종 전략 모음

- MovingAverageCrossStrategy: 이동평균선 골든/데드크로스 (SMA Crossover)
- SuperTrendStrategy: ATR 기반 SuperTrend 지표
- DonchianChannelBreakoutStrategy: 돈키안 채널 돌파 (Turtle Trading)
- ATRTrailingStopStrategy: ATR 추적 손절 전략
- ParabolicSARStrategy: 파라볼릭 SAR (Stop and Reverse)
- IchimokuCloudStrategy: 일목균형표
"""
from .moving_average import MovingAverageCrossStrategy
from .supertrend import SuperTrendStrategy
from .donchian_channel import DonchianChannelBreakoutStrategy
from .atr_trailing_stop import ATRTrailingStopStrategy
from .parabolic_sar import ParabolicSARStrategy
from .ichimoku_cloud import IchimokuCloudStrategy

__all__ = [
    'MovingAverageCrossStrategy',
    'SuperTrendStrategy',
    'DonchianChannelBreakoutStrategy',
    'ATRTrailingStopStrategy',
    'ParabolicSARStrategy',
    'IchimokuCloudStrategy',
]
