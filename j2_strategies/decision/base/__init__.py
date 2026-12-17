"""
전략 베이스 모듈

모든 전략이 상속받아야 하는 기본 클래스와 신호 정의를 제공합니다.
"""
from .strategy_base import StrategyBase, SimpleStrategy, calculate_target_price, calculate_stop_loss
from .signal import Signal, SignalType, create_buy_signal, create_sell_signal, create_hold_signal
from j2_strategies.position_sizing_strategy import (
    PositionSizer, PositionSize, PositionSizingType,
    get_position_sizer
)

__all__ = [
    # 전략 베이스
    'StrategyBase',
    'SimpleStrategy',

    # 신호
    'Signal',
    'SignalType',
    'create_buy_signal',
    'create_sell_signal',
    'create_hold_signal',

    # 유틸리티
    'calculate_target_price',
    'calculate_stop_loss',

    # 포지션 크기 전략
    'PositionSizer',
    'PositionSize',
    'PositionSizingType',
    'get_position_sizer',
]



