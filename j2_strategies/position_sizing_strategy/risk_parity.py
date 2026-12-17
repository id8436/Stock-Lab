"""
리스크 균등 배분 전략 (Risk Parity Sizer)

각 포지션이 전체 포트폴리오에 동일한 리스크를 기여하도록 조절.

장점: 분산 투자에 적합, 리스크 관리 우수
단점: 복잡한 계산, 여러 종목 필요
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class RiskParitySizer(PositionSizer):
    """리스크 균등 배분 전략"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        target_risk = self.params.get('target_risk_per_position', 0.02)  # 포지션당 2% 리스크
        volatility = kwargs.get('volatility', kwargs.get('atr', current_price * 0.02))  # 기본 2%

        # 포트폴리오 가치 기준으로 계산
        portfolio_val = portfolio_value if portfolio_value else available_cash

        # 목표 리스크 금액
        target_risk_amount = portfolio_val * target_risk

        # 변동성 고려한 포지션 크기
        volatility_ratio = volatility / current_price if current_price > 0 else 0.02
        position_amount = target_risk_amount / volatility_ratio if volatility_ratio > 0 else 0.0

        # 가용 자금 내로 제한
        position_amount = min(position_amount, available_cash)
        ratio = position_amount / available_cash if available_cash > 0 else 0.0
        quantity = position_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=position_amount,
            ratio=ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.RISK_PARITY,
            reason=f"리스크 균등: {target_risk * 100:.1f}% 리스크 목표",
            metadata={
                'target_risk': target_risk,
                'volatility': volatility,
                'portfolio_value': portfolio_val
            }
        )
