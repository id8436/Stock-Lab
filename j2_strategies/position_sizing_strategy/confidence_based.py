"""
신뢰도 기반 전략 (Confidence Based Sizer)

신호의 confidence에 비례하여 투자 금액을 조절합니다.
예: confidence=0.5 → 10%, confidence=0.9 → 30%

장점: 확신도에 따른 유연한 대응
단점: confidence 계산이 정확해야 함
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class ConfidenceBasedSizer(PositionSizer):
    """신뢰도 기반 전략 - 추천"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        min_ratio = self.params.get('min_ratio', 0.05)  # 최소 5%
        max_ratio = self.params.get('max_ratio', 0.3)  # 최대 30%
        confidence_threshold = self.params.get('confidence_threshold', 0.3)  # 최소 신뢰도

        # confidence가 threshold 이하면 투자 안함
        if signal_confidence < confidence_threshold:
            return PositionSize(
                amount=0.0,
                ratio=0.0,
                quantity=0.0,
                sizing_type=PositionSizingType.CONFIDENCE_BASED,
                reason=f"신뢰도 부족: {signal_confidence:.2f} < {confidence_threshold:.2f}"
            )

        # confidence를 0~1 범위로 정규화 후 min_ratio ~ max_ratio로 매핑
        normalized_confidence = (signal_confidence - confidence_threshold) / (1.0 - confidence_threshold)
        ratio = round(min_ratio + (max_ratio - min_ratio) * normalized_confidence, 10)

        actual_amount = round(available_cash * ratio, 2)
        quantity = actual_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=actual_amount,
            ratio=ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.CONFIDENCE_BASED,
            reason=f"신뢰도 기반: {signal_confidence:.2f} → {ratio * 100:.1f}%",
            metadata={
                'confidence': signal_confidence,
                'min_ratio': min_ratio,
                'max_ratio': max_ratio
            }
        )

    @property
    def min_ratio(self) -> float:
        return self.params.get('min_ratio', 0.05)

    @property
    def max_ratio(self) -> float:
        return self.params.get('max_ratio', 0.3)

