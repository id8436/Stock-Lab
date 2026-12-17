"""
고정 비율 전략 (Fixed Ratio Sizer)

항상 가용 자금의 일정 비율을 투자합니다.
예: 신호가 나오면 항상 현금의 20%를 투자

장점: 자본 증가에 따라 자동 조절
단점: 신뢰도를 고려하지 않음
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class FixedRatioSizer(PositionSizer):
    """고정 비율 전략"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        fixed_ratio = self.params.get('fixed_ratio', 0.2)  # 기본 20%

        actual_amount = available_cash * fixed_ratio
        quantity = actual_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=actual_amount,
            ratio=fixed_ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.FIXED_RATIO,
            reason=f"고정 비율 전략: {fixed_ratio * 100:.1f}%",
            metadata={'fixed_ratio': fixed_ratio}
        )
