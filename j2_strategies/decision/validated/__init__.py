"""
검증된 전략 모음 (Validated Strategies)

모든 전략은 널리 통용되는 이름으로 구성되어 있습니다.

카테고리:
- trend_following/: 추세 추종 (MA Crossover, SuperTrend, Donchian, ATR Trailing, Parabolic SAR, Ichimoku)
- mean_reversion/: 평균 회귀 (Bollinger Band)
- momentum/: 모멘텀 (RSI, Stochastic RSI, RSI+MA, Williams %R)
- technical_indicators/: 기술적 지표 (MACD, MFI, Volume Profile, Granville's Law)
- volatility/: 변동성 (Bollinger Breakout, Keltner Channel)
"""

from .trend_following.moving_average import MovingAverageCrossStrategy
from .momentum.rsi_momentum import RSIMomentumStrategy

__all__ = [
	'MovingAverageCrossStrategy',
	'RSIMomentumStrategy',
]

