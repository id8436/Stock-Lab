"""
켈리 공식 전략 (Kelly Criterion Sizer)

수학적으로 최적화된 투자 비율을 계산합니다.
Kelly% = (Win_Rate * Avg_Win - Loss_Rate * Avg_Loss) / Avg_Win

장점: 장기적으로 자본 증가율 최대화
단점: 과거 데이터가 필요, 계산 복잡
"""
from .base_position_sizing import PositionSizer, PositionSize, PositionSizingType


class KellyCriterionSizer(PositionSizer):
    """켈리 공식 전략 - 수학적 최적화"""

    def calculate(self, signal_confidence: float, available_cash: float,
                  current_price: float, portfolio_value: float = None, **kwargs) -> PositionSize:
        # 과거 통계 (백테스트 결과에서 가져오거나 파라미터로 전달)
        win_rate = kwargs.get('win_rate', self.params.get('win_rate', 0.55))  # 승률 55%
        avg_win = kwargs.get('avg_win', self.params.get('avg_win', 0.05))  # 평균 수익 5%
        avg_loss = kwargs.get('avg_loss', self.params.get('avg_loss', 0.03))  # 평균 손실 3%
        kelly_fraction = self.params.get('kelly_fraction', 0.25)  # 켈리 공식의 25%만 사용 (보수적)

        # 켈리 공식
        loss_rate = 1.0 - win_rate
        kelly_percent = (win_rate * avg_win - loss_rate * avg_loss) / avg_win if avg_win > 0 else 0.0

        # 보수적으로 조정
        kelly_percent = max(0.0, kelly_percent)  # 음수 방지
        adjusted_kelly = kelly_percent * kelly_fraction

        # confidence로 추가 조정
        final_ratio = adjusted_kelly * signal_confidence
        final_ratio = min(final_ratio, 0.5)  # 최대 50%로 제한

        actual_amount = available_cash * final_ratio
        quantity = actual_amount / current_price if current_price > 0 else 0.0

        return PositionSize(
            amount=actual_amount,
            ratio=final_ratio,
            quantity=quantity,
            sizing_type=PositionSizingType.KELLY_CRITERION,
            reason=f"켈리 공식: {kelly_percent * 100:.1f}% × {kelly_fraction} × {signal_confidence:.2f}",
            metadata={
                'kelly_percent': kelly_percent,
                'kelly_fraction': kelly_fraction,
                'win_rate': win_rate,
                'avg_win': avg_win,
                'avg_loss': avg_loss
            }
        )
