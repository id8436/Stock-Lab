"""
추세 추종 전략: 기울기 변화 기반 전략

평균가보다 낮은 가격에서 기울기가 상승 전환할 때 매수하는 전략
"""
import pandas as pd
from j2_strategy.decision.base import (
    StrategyBase,
    Signal,
    create_buy_signal,
    create_hold_signal,
    calculate_target_price
)


class GradientChangeStrategy(StrategyBase):
    """
    기울기 변화 전략

    원리:
    - 일정 기간의 평균가보다 현재가가 낮을 때
    - 최근 기울기가 상승세로 전환하면 매수

    파라미터:
    - interval: 분석 기간 (캔들 개수, 권장: 20-50)
    - recent_check_interval: 최근 기울기 계산 기간 (권장: 5-20)
    - weight: 평균가 대비 허용 하락폭 (0.02 = 2% 하락까지 허용)
    - target_price_ratio: 목표 수익률 (0.02 = 2%)
    """

    # 파라미터 매핑: Optuna 등 최적화 도구에서 param1, param2 사용 가능
    PARAM_MAP = {
        'param1': 'interval',              # 평균 계산 기간
        'param2': 'recent_check_interval', # 최근 기울기 계산 기간
        'param3': 'weight',                # 평균 대비 허용 하락폭
        'param4': 'target_price_ratio',    # 목표 수익률
    }

    PARAM_DESCRIPTIONS = {
        'interval': '평균 계산 기간 (캔들 개수, 권장: 20-50)',
        'recent_check_interval': '최근 기울기 계산 기간 (권장: 5-20)',
        'weight': '평균가 대비 허용 하락폭 (0.02 = 2%)',
        'target_price_ratio': '목표 수익률 (0.02 = 2%)',
    }

    def __init__(self,
                 interval: int = 30,
                 recent_check_interval: int = 5,
                 weight: float = 0.02,
                 target_price_ratio: float = 0.02,
                 **kwargs):
        """
        Args:
            interval (param1): 평균 계산 기간
            recent_check_interval (param2): 최근 기울기 계산 기간
            weight (param3): 평균 대비 허용 하락폭 비율
            target_price_ratio (param4): 목표 수익률
        """
        self.interval = interval
        self.recent_check_interval = recent_check_interval
        self.weight = weight
        self.target_price_ratio = target_price_ratio
        super().__init__(name="GradientChange", **kwargs)

    def validate_params(self):
        """파라미터 검증"""
        if self.interval <= 0:
            raise ValueError("interval은 양수여야 합니다")
        if self.recent_check_interval <= 0:
            raise ValueError("recent_check_interval은 양수여야 합니다")
        if self.recent_check_interval >= self.interval:
            raise ValueError("recent_check_interval은 interval보다 작아야 합니다")
        if self.weight < 0 or self.weight > 1:
            raise ValueError("weight는 0과 1 사이여야 합니다")
        if self.target_price_ratio <= 0:
            raise ValueError("target_price_ratio는 양수여야 합니다")

    def get_required_data_length(self) -> int:
        """필요한 최소 데이터 길이"""
        return self.interval + 1

    def generate_signal(self, data_df: pd.DataFrame) -> Signal:
        """
        거래 신호 생성

        Args:
            data_df: OHLCV 데이터프레임

        Returns:
            Signal: 거래 신호
        """
        # 데이터 길이 확인
        if len(data_df) < self.get_required_data_length():
            return create_hold_signal(reason="데이터 부족")

        try:
            # 가격 데이터 추출 (대소문자 무관)
            close_col = 'Close' if 'Close' in data_df.columns else 'close'

            current = data_df.iloc[-1][close_col]
            last = data_df.iloc[-self.recent_check_interval][close_col]
            little_ago = data_df.iloc[-self.interval][close_col]

            # 평균가 계산
            mean_price = data_df.iloc[-self.interval:][close_col].mean()

            # 최근 기울기 계산
            recent_grad = (current - last) / self.recent_check_interval

            # 매수 조건 체크
            # 1. 현재가가 평균가보다 낮음 (weight 만큼의 여유)
            # 2. 최근 기울기가 양수 (상승 전환)
            if current <= mean_price * (1 - self.weight) and recent_grad > 0:
                target = calculate_target_price(current, self.target_price_ratio)

                confidence = min(1.0, recent_grad / (mean_price * 0.01))  # 기울기 기반 신뢰도

                return create_buy_signal(
                    target_price=target,
                    confidence=confidence,
                    reason=f"평균가({mean_price:.2f}) 대비 {((current/mean_price - 1) * 100):.2f}% 하락 + 상승 전환",
                    mean_price=mean_price,
                    current_price=current,
                    recent_gradient=recent_grad
                )

            return create_hold_signal(
                reason=f"조건 불만족 (현재가: {current:.2f}, 평균: {mean_price:.2f}, 기울기: {recent_grad:.6f})"
            )

        except Exception as e:
            return create_hold_signal(reason=f"오류 발생: {e}")


# AI_SPEC §2.2 MUST: 전략 출력은 Signal 객체여야 하며 tuple 반환은 금지.
# 과거 (bool, target_price, qty) tuple을 반환하던 래퍼는 계�� 위반이라 제거됨.
# 호출측은 `GradientChangeStrategy(...).generate_signal(df)`을 직접 사용하고,
# 수량이 필요하면 `position_sizing_strategy`를 사용할 것.
def lowerThanMean_PlusGradient(data_df, **params) -> Signal:
    """
    [하위호환/얇은 래퍼] Signal 객체를 그대로 반환한다.

    Args:
        data_df: OHLCV 데이터프레임
        **params: 파라미터
            - param1: interval (기본값: 30)
            - param2: recent_check_interval (기본값: 5)
            - param3: weight (기본값: 0.02)
            - param4: target_price_ratio (기본값: 0.02)

    Returns:
        Signal: AI_SPEC §4 규격의 시그널 객체
    """
    strategy = GradientChangeStrategy(
        interval=params.get('param1', 30),
        recent_check_interval=params.get('param2', 5),
        weight=params.get('param3', 0.02),
        target_price_ratio=params.get('param4', 0.02)
    )
    return strategy.generate_signal(data_df)


# 그리드 서치용 파라미터 예시
PARAM_GRID_EXAMPLE = {
    'interval': [20, 30, 40, 50],
    'recent_check_interval': [5, 10, 15, 20],
    'weight': [0.005, 0.01, 0.015, 0.02, 0.025],
    'target_price_ratio': [0.01, 0.015, 0.02, 0.025, 0.03],
}


if __name__ == "__main__":
    # 테스트 코드
    import numpy as np

    # 샘플 데이터 생성
    dates = pd.date_range('2024-01-01', periods=100, freq='1min')
    prices = 100 + np.cumsum(np.random.randn(100) * 0.5)  # 랜덤워크

    test_df = pd.DataFrame({
        'Time': dates,
        'Open': prices,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Close': prices,
        'Volume': np.random.randint(1000, 10000, 100)
    })

    # 전략 테스트
    strategy = GradientChangeStrategy(
        interval=30,
        recent_check_interval=5,
        weight=0.02,
        target_price_ratio=0.02
    )

    signal = strategy.generate_signal(test_df)
    print(f"전략: {strategy}")
    print(f"신호: {signal.signal_type.value}")
    print(f"이유: {signal.reason}")
    if signal.is_buy():
        print(f"목표가: {signal.target_price:.2f}")
        print(f"신뢰도: {signal.confidence:.2%}")

