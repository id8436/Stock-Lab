"""
추세 추종: 이동평균선 크로스 전략

단기/장기 이동평균선의 교차를 이용한 전통적인 추세 추종 전략
"""
import pandas as pd
from typing import Optional, Dict, Any
from j2_strategy.decision.base import (
    StrategyBase,
    Signal,
    create_buy_signal,
    create_sell_signal,
    create_hold_signal,
    calculate_target_price
)


class MovingAverageCrossStrategy(StrategyBase):
    """
    이동평균선 크로스 전략

    원리:
    - 단기 이동평균선이 장기 이동평균선을 상향 돌파 (골든크로스) → 매수
    - 단기 이동평균선이 장기 이동평균선을 하향 돌파 (데드크로스) → 매도

    파라미터:
    - short_window: 단기 이동평균 기간 (권장: 5-20)
    - long_window: 장기 이동평균 기간 (권장: 20-200)
    - target_price_ratio: 목표 수익률
    """

    # 파라미터 매핑
    PARAM_MAP = {
        'param1': 'short_window',       # 단기 이동평균 기간
        'param2': 'long_window',        # 장기 이동평균 기간
        'param3': 'target_price_ratio', # 목표 수익률
    }

    PARAM_DESCRIPTIONS = {
        'short_window': '단기 이동평균 기간 (권장: 5-20)',
        'long_window': '장기 이동평균 기간 (권장: 20-200)',
        'target_price_ratio': '목표 수익률 (0.03 = 3%)',
    }

    def __init__(self,
                 short_window: int = 20,
                 long_window: int = 50,
                 target_price_ratio: float = 0.03,
                 **kwargs):
        self.short_window = short_window
        self.long_window = long_window
        self.target_price_ratio = target_price_ratio
        super().__init__(name="MA_Cross", **kwargs)

    def validate_params(self):
        if self.short_window >= self.long_window:
            raise ValueError("short_window은 long_window보다 작아야 합니다")
        if self.short_window <= 0 or self.long_window <= 0:
            raise ValueError("window는 양수여야 합니다")

    def get_required_data_length(self) -> int:
        return self.long_window + 2  # 크로스 판단을 위해 +2

    def generate_signal(self, data_df: pd.DataFrame,
                       restore_info: Optional[Dict[str, Any]] = None) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return create_hold_signal(reason="데이터 부족")

        try:
            close_col = 'Close' if 'Close' in data_df.columns else 'close'

            # 이동평균선 계산
            short_ma = data_df[close_col].rolling(window=self.short_window).mean()
            long_ma = data_df[close_col].rolling(window=self.long_window).mean()

            current_price = data_df.iloc[-1][close_col]
            current_short = short_ma.iloc[-1]
            current_long = long_ma.iloc[-1]
            prev_short = short_ma.iloc[-2]
            prev_long = long_ma.iloc[-2]

            # 골든크로스 (매수)
            if prev_short <= prev_long and current_short > current_long:
                target = calculate_target_price(current_price, self.target_price_ratio)
                return create_buy_signal(
                    target_price=target,
                    confidence=0.7,
                    reason=f"골든크로스 발생 (단기MA: {current_short:.2f} > 장기MA: {current_long:.2f})",
                    short_ma=current_short,
                    long_ma=current_long
                )

            # 데드크로스 (매도)
            elif prev_short >= prev_long and current_short < current_long:
                return create_sell_signal(
                    confidence=0.7,
                    reason=f"데드크로스 발생 (단기MA: {current_short:.2f} < 장기MA: {current_long:.2f})",
                    short_ma=current_short,
                    long_ma=current_long
                )

            # 추세 유지
            else:
                if current_short > current_long:
                    trend = "상승 추세"
                else:
                    trend = "하락 추세"
                return create_hold_signal(
                    reason=f"{trend} 유지 중 (단기: {current_short:.2f}, 장기: {current_long:.2f})"
                )

        except Exception as e:
            return create_hold_signal(reason=f"오류 발생: {e}")


# 그리드 서치용 파라미터
PARAM_GRID_EXAMPLE = {
    'short_window': [5, 10, 20, 30],
    'long_window': [50, 100, 200],
    'target_price_ratio': [0.02, 0.03, 0.05],
}

