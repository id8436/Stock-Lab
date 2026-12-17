"""
포지션 크기 전략 (Position Sizing Strategy)

"얼마나 사야 하는가?"를 결정하는 전략들을 제공합니다.

사용 가능한 전략:
- FixedAmountSizer: 고정 금액
- FixedRatioSizer: 고정 비율
- ConfidenceBasedSizer: 신뢰도 기반 (추천)
- KellyCriterionSizer: 켈리 공식
- VolatilityAdjustedSizer: 변동성 조정 (추천)
- RiskParitySizer: 리스크 균등 배분
"""
from .base_position_sizing import (
    PositionSizer,
    PositionSize,
    PositionSizingType,
    get_position_sizer
)

# 각 전략은 lazy loading으로 필요할 때만 import됩니다
# 사용법: get_position_sizer(PositionSizingType.CONFIDENCE_BASED, **params)

__all__ = [
    'PositionSizer',
    'PositionSize',
    'PositionSizingType',
    'get_position_sizer',
]
