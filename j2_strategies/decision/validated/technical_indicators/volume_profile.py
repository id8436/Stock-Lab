"""
Volume Profile Strategy

매물대(Volume Profile) 분석을 통해 지지선/저항선을 파악하고 매매 신호를 생성합니다.

전략 개요:
- 과거 거래량이 집중된 가격대 = 매물대
- 현재가가 매물대 아래 → 저항선 (매도 압력)
- 현재가가 매물대 위 → 지지선 (매수 지지)

계산 방식:
1. 가격 범위를 1% 단위로 분할
2. 각 구간에서 거래된 총 거래량 집계
3. 가장 거래량이 많은 구간 = 매물대

매수 신호:
- 현재가가 매물대에 근접 (저평가)
- distance가 작을수록 높은 신뢰도

매도 신호:
- 현재가가 매물대에서 멀리 떨어짐 (고평가)
- distance가 클수록 높은 신뢰도

특징:
- 정규화된 데이터 필요 (마지막 가격 = 100%)
- 매물대는 강력한 지지/저항 역할
- 중장기 전략에 적합

참고:
- 원본: 없어질 것들/strategy_base/check.py의 volume_profile()
- 개선: StrategyBase 상속, 신호 생성 로직 명확화
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class VolumeProfileStrategy(StrategyBase):
    """
    매물대 분석 기반 전략

    Parameters:
        unit_price: 가격 구간 단위 (%, 기본 1.0)
        buy_threshold: 매수 판단 거리 임계값 (%, 기본 2.0)
        sell_threshold: 매도 판단 거리 임계값 (%, 기본 5.0)
    """

    PARAM_MAP = {
        'param1': 'unit_price',
        'param2': 'buy_threshold',
        'param3': 'sell_threshold',
    }

    PARAM_DESCRIPTIONS = {
        'unit_price': '가격 구간 단위 (%, 일반적으로 1.0)',
        'buy_threshold': '매수 판단 거리 (%, 가까울수록 매수)',
        'sell_threshold': '매도 판단 거리 (%, 멀수록 매도)',
    }

    def __init__(
        self,
        unit_price: float = 1.0,
        buy_threshold: float = 2.0,
        sell_threshold: float = 5.0,
        **kwargs
    ):
        # super().__init__() 내부에서 validate_params()가 호출되므로
        # self.unit_price 등을 설정하기 전에 kwargs에 병합해 params에 반영되도록 함
        kwargs.setdefault('unit_price', unit_price)
        kwargs.setdefault('buy_threshold', buy_threshold)
        kwargs.setdefault('sell_threshold', sell_threshold)
        super().__init__(**kwargs)
        self.unit_price = self.params['unit_price']
        self.buy_threshold = self.params['buy_threshold']
        self.sell_threshold = self.params['sell_threshold']

    def validate_params(self):
        """파라미터 유효성 검사"""
        assert self.unit_price > 0, "unit_price는 0보다 커야 합니다"
        assert self.buy_threshold > 0, "buy_threshold는 0보다 커야 합니다"
        assert self.sell_threshold > self.buy_threshold, \
            "sell_threshold는 buy_threshold보다 커야 합니다"

    def calculate_volume_profile(self, df: pd.DataFrame) -> tuple[float, pd.DataFrame]:
        """
        매물대 계산

        Args:
            df: OHLCV 데이터프레임 (정규화된 데이터, close=100% 기준)

        Returns:
            (매물대 가격, 매물대 데이터프레임)
        """
        df = df.copy()

        # 정규화: 마지막 close를 100으로
        last_close = df['Close'].iloc[-1]
        df[['Open', 'High', 'Low', 'Close']] = \
            df[['Open', 'High', 'Low', 'Close']] / last_close * 100

        # 거래량도 정규화 (중간값 기준)
        volume_median = df['Volume'].median()
        if volume_median > 0:
            df['Volume'] = df['Volume'] / volume_median * 100

        # 가격 범위 설정
        price_min = int(df['Close'].min())
        price_max = int(df['Close'].max())

        # 매물대 데이터프레임 생성
        barrier = pd.DataFrame()
        price_ranges = range(price_min, price_max + int(self.unit_price), int(self.unit_price))

        # 각 가격 구간별 거래량 집계
        for price_range in price_ranges:
            # 구간의 중간값을 인덱스로 사용
            center = price_range + self.unit_price / 2
            # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Volume'으로 사용해야 함
            barrier.loc[center, 'Volume'] = 0

        for price_range in price_ranges:
            # 해당 구간에 속하는 데이터 필터링
            mask = (df['Close'] >= price_range) & (df['Close'] < price_range + self.unit_price)
            barrier.loc[price_range + self.unit_price / 2, 'Volume'] += df[mask]['Volume'].sum()

        # 최대 거래량 구간 = 매물대
        if len(barrier) > 0 and barrier['Volume'].max() > 0:
            volume_profile_idx = barrier['Volume'].idxmax()
            return float(volume_profile_idx), barrier
        else:
            return 100.0, barrier  # 기본값

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        매물대 기반 신호 생성

        Args:
            data_df: OHLCV 데이터프레임
            restore_info: 원본 가격 복원 정보 (사용 안 함)

        Returns:
            Signal 객체
        """
        # 최소 데이터 요구사항
        if len(data_df) < 20:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"데이터 부족: {len(data_df)} < 20"
            )

        try:
            # 매물대 계산
            volume_profile_line, barrier_df = self.calculate_volume_profile(data_df)

            # 현재가 (정규화 기준 100)
            current_price = 100.0

            # 매물대와의 거리 (%)
            distance = abs(current_price - volume_profile_line)

            # 매수 신호: 매물대에 근접
            if distance <= self.buy_threshold:
                confidence = 1.0 - (distance / self.buy_threshold)

                return Signal(
                    signal_type=SignalType.BUY,
                    confidence=confidence,
                    reason=f"매물대 근접 (거리: {distance:.2f}%)",
                    metadata={
                        'volume_profile_line': volume_profile_line,
                        'current_price': current_price,
                        'distance': distance,
                        'buy_threshold': self.buy_threshold
                    }
                )

            # 매도 신호: 매물대에서 멀리 떨어짐
            elif distance >= self.sell_threshold:
                confidence = min((distance - self.sell_threshold) / self.sell_threshold, 1.0)

                return Signal(
                    signal_type=SignalType.SELL,
                    confidence=confidence,
                    reason=f"매물대 이탈 (거리: {distance:.2f}%)",
                    metadata={
                        'volume_profile_line': volume_profile_line,
                        'current_price': current_price,
                        'distance': distance,
                        'sell_threshold': self.sell_threshold
                    }
                )

            # 중립 구간
            else:
                return Signal(
                    signal_type=SignalType.HOLD,
                    confidence=0.0,
                    reason=f"매물대 중립 구간 (거리: {distance:.2f}%)",
                    metadata={
                        'volume_profile_line': volume_profile_line,
                        'current_price': current_price,
                        'distance': distance
                    }
                )

        except Exception as e:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"매물대 계산 오류: {str(e)}"
            )


# 사용 예시
if __name__ == '__main__':
    # 예시 데이터 생성
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    np.random.seed(42)

    close_price = 100 + np.cumsum(np.random.randn(100) * 2)
    df = pd.DataFrame({
        'Close': close_price,
        'Open': close_price * 0.99,
        'High': close_price * 1.02,
        'Low': close_price * 0.98,
        'Volume': np.random.randint(1000, 10000, 100)
    }, index=dates)

    # 전략 실행
    strategy = VolumeProfileStrategy(
        unit_price=1.0,
        buy_threshold=2.0,
        sell_threshold=5.0
    )

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.metadata and 'volume_profile_line' in signal.metadata:
        print(f"매물대: {signal.metadata['volume_profile_line']:.2f}")
        print(f"현재가: {signal.metadata['current_price']:.2f}")
        print(f"거리: {signal.metadata['distance']:.2f}%")





