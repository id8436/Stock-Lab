"""
변동성 조정 전략 (Volatility Adjusted Sizer)

변동성(ATR)에 따라 포지션 크기를 조절합니다.
변동성이 클수록 포지션을 줄여서 리스크 관리.

장점: 시장 상황에 따른 동적 대응
단점: 변동성 계산 필요
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class VolatilityAdjustedSizer(PositionSizer):
    """변동성 조정 전략 - 추천"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        # ATR (Average True Range) 또는 표준편차로 변동성 측정
        volatility = kwargs.get('volatility', kwargs.get('atr', None))

        if volatility is None:
            # 변동성 정보 없으면 기본 비율 사용
            ratio = 0.1
            reason = "변동성 정보 없음, 기본 비율 사용"
        else:
            # 변동성이 클수록 포지션 축소
            base_ratio = self.params.get('base_ratio', 0.2)  # 기본 20%
            volatility_threshold = self.params.get('volatility_threshold', 0.02)  # 기준 변동성 2%

            # 변동성 비율 계산
            volatility_ratio = volatility / current_price if current_price > 0 else 0.0
            adjustment_factor = min(volatility_threshold / volatility_ratio, 1.0) if volatility_ratio > 0 else 1.0

            ratio = base_ratio * adjustment_factor * signal_confidence
            ratio = max(0.05, min(ratio, 0.3))  # 5~30% 범위로 제한
            reason = f"변동성 조정: {volatility_ratio * 100:.2f}% → {ratio * 100:.1f}%"

        actual_amount = available_cash * ratio
        quantity = actual_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=actual_amount,
            ratio=ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.VOLATILITY_ADJUSTED,
            reason=reason,
            metadata={'volatility': volatility, 'confidence': signal_confidence}
        )
