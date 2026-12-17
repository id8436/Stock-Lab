"""
모멘텀 전략: RSI 기반 모멘텀 전략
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


class RSIMomentumStrategy(StrategyBase):
    """
    RSI 모멘텀 전략

    원리:
    - RSI가 과매도 구간(30 이하)에서 상승 전환 → 매수
    - RSI가 과매수 구간(70 이상)에서 하락 전환 → 매도

    파라미터:
    - period: RSI 계산 기간 (권장: 14)
    - oversold: 과매도 기준선 (권장: 20-30)
    - overbought: 과매수 기준선 (권장: 70-80)
    - target_price_ratio: 목표 수익률
    """

    # 파라미터 매핑
    PARAM_MAP = {
        'param1': 'period',             # RSI 계산 기간
        'param2': 'oversold',           # 과매도 기준선
        'param3': 'overbought',         # 과매수 기준선
        'param4': 'target_price_ratio', # 목표 수익률
    }

    PARAM_DESCRIPTIONS = {
        'period': 'RSI 계산 기간 (권장: 14)',
        'oversold': '과매도 기준선 (권장: 20-30)',
        'overbought': '과매수 기준선 (권장: 70-80)',
        'target_price_ratio': '목표 수익률 (0.025 = 2.5%)',
    }

    def __init__(self,
                 period: int = 14,
                 oversold: float = 30,
                 overbought: float = 70,
                 target_price_ratio: float = 0.025,
                 **kwargs):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought
        self.target_price_ratio = target_price_ratio
        super().__init__(name="RSI_Momentum", **kwargs)

    def validate_params(self):
        if self.period <= 0:
            raise ValueError("period는 양수여야 합니다")
        if not (0 < self.oversold < self.overbought < 100):
            raise ValueError("0 < oversold < overbought < 100 이어야 합니다")

    def get_required_data_length(self) -> int:
        return self.period + 2

    def calculate_rsi(self, prices: pd.Series) -> pd.Series:
        """RSI 계산"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.period).mean()

        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def generate_signal(self, data_df: pd.DataFrame,
                       restore_info: Optional[Dict[str, Any]] = None) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return create_hold_signal(reason="데이터 부족")

        try:
            close_col = 'Close' if 'Close' in data_df.columns else 'close'

            # RSI 계산
            rsi = self.calculate_rsi(data_df[close_col])
            current_rsi = rsi.iloc[-1]
            prev_rsi = rsi.iloc[-2]
            current_price = data_df.iloc[-1][close_col]

            # 과매도에서 상승 전환 (매수)
            if prev_rsi <= self.oversold and current_rsi > self.oversold:
                target = calculate_target_price(current_price, self.target_price_ratio)
                confidence = min(1.0, (self.oversold - prev_rsi) / self.oversold)

                return create_buy_signal(
                    target_price=target,
                    confidence=confidence,
                    reason=f"RSI 과매도 탈출 ({prev_rsi:.1f} → {current_rsi:.1f})",
                    rsi=current_rsi
                )

            # 과매수에서 하락 전환 (매도)
            elif prev_rsi >= self.overbought and current_rsi < self.overbought:
                confidence = min(1.0, (prev_rsi - self.overbought) / (100 - self.overbought))

                return create_sell_signal(
                    confidence=confidence,
                    reason=f"RSI 과매수 이탈 ({prev_rsi:.1f} → {current_rsi:.1f})",
                    rsi=current_rsi
                )

            # 중립
            else:
                if current_rsi < self.oversold:
                    status = "과매도"
                elif current_rsi > self.overbought:
                    status = "과매수"
                else:
                    status = "중립"

                return create_hold_signal(
                    reason=f"RSI {status} (현재: {current_rsi:.1f})"
                )

        except Exception as e:
            return create_hold_signal(reason=f"오류 발생: {e}")


# 그리드 서치용 파라미터
PARAM_GRID_EXAMPLE = {
    'period': [7, 14, 21],
    'oversold': [20, 25, 30],
    'overbought': [70, 75, 80],
    'target_price_ratio': [0.015, 0.02, 0.025, 0.03],
}

