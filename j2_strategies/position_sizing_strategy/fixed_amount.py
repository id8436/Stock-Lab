"""
고정 금액 전략 (Fixed Amount Sizer)

항상 일정한 금액을 투자합니다.
예: 신호가 나오면 항상 10만원씩 투자

장점: 단순, 예측 가능
단점: 자본 증가를 활용 못함, 리스크 관리 부족
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class FixedAmountSizer(PositionSizer):
    """고정 금액 전략"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        fixed_amount = self.params.get('fixed_amount', 100000)  # 기본 10만원

        # 고정 금액 그대로 반환 (현금 초과 여부는 호출자 책임)
        actual_amount = fixed_amount
        ratio = actual_amount / available_cash if available_cash > 0 else 0.0
        ratio = min(ratio, 1.0)  # 비율은 1.0 초과하지 않도록
        quantity = actual_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=actual_amount,
            ratio=ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.FIXED_AMOUNT,
            reason=f"고정 금액 전략: {fixed_amount:,.0f}원",
            metadata={'requested_amount': fixed_amount}
        )
