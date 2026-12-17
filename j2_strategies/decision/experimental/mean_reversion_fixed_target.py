"""
Mean Reversion with Fixed Target Strategy

평균 회귀 + 고정 수익률 목표 전략

전략 개요:
- 종가가 이동평균선 아래로 떨어지면 매수 (평균 회귀 예상)
- 매수가 대비 일정 비율(%) 상승 시 매도 (고정 수익 실현)
- 횡보장에서 효과적, 추세장에서는 비효율적

매수 조건:
- 전일: 종가 > 이동평균선
- 당일: 종가 < 이동평균선 (하향 돌파)
- → 과도하게 하락한 시점을 저점으로 판단

매도 조건:
- 당일 고가가 매수가 × (1 + profit_target) 도달 시
- 예: profit_target=0.02 → 2% 수익 시 매도

특징:
- 명확한 손익 구조 (고정 수익률)
- 빠른 청산으로 자금 회전율 높음
- 손절 로직 추가 가능 (stop_loss)

참고:
- 원본: experimental/mean_reversion_fixed_target_legacy.py
- 개선: StrategyBase 상속, 손절 로직 추가, 신뢰도 계산
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class MeanReversionFixedTargetStrategy(StrategyBase):
    """
    평균 회귀 + 고정 목표 수익률 전략

    Parameters:
        window: 이동평균 기간 (기본 5일)
        profit_target: 목표 수익률 (기본 0.02 = 2%)
        stop_loss: 손절 비율 (기본 None, 예: 0.03 = -3%)
    """

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'profit_target',
        'param3': 'stop_loss',
    }

    PARAM_DESCRIPTIONS = {
        'window': '이동평균 기간 (일반적으로 5~20)',
        'profit_target': '목표 수익률 (예: 0.02 = 2%)',
        'stop_loss': '손절 비율 (예: 0.03 = -3%, None이면 손절 안함)',
    }

    def __init__(
        self,
        window: int = 5,
        profit_target: float = 0.02,
        stop_loss: Optional[float] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.window = self.params.get('window', window)
        self.profit_target = self.params.get('profit_target', profit_target)
        self.stop_loss = self.params.get('stop_loss', stop_loss)

    def validate_params(self):
        """파라미터 유효성 검사"""
        assert self.window > 0, "window는 0보다 커야 합니다"
        assert self.profit_target > 0, "profit_target은 0보다 커야 합니다"
        if self.stop_loss is not None:
            assert self.stop_loss > 0, "stop_loss는 0보다 커야 합니다 (양수로 입력)"

    def calculate_ma(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        이동평균선 계산

        Args:
            df: OHLCV 데이터프레임

        Returns:
            MA 컬럼이 추가된 데이터프레임
        """
        df = df.copy()
        ma_column = f'ma_{self.window}'
        # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Close'로 사용해야 함
        df[ma_column] = df['Close'].rolling(window=self.window).mean()
        return df

    def detect_cross_below(self, df: pd.DataFrame) -> tuple[bool, float]:
        """
        이동평균선 하향 돌파 감지

        Args:
            df: MA 계산이 완료된 데이터프레임

        Returns:
            (crossed, distance_pct)
            - crossed: 하향 돌파 여부
            - distance_pct: 이동평균선으로부터 거리 (%)
        """
        ma_column = f'ma_{self.window}'

        current_close = df['Close'].iloc[-1]
        prev_close = df['Close'].iloc[-2]
        current_ma = df[ma_column].iloc[-1]
        prev_ma = df[ma_column].iloc[-2]

        # NaN 체크
        if pd.isna(current_ma) or pd.isna(prev_ma):
            return False, 0.0

        # 하향 돌파: 위 → 아래
        crossed = (prev_close >= prev_ma) and (current_close < current_ma)

        # 거리 계산 (%)
        distance_pct = abs(current_close - current_ma) / current_ma * 100

        return crossed, distance_pct

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        평균 회귀 신호 생성

        Args:
            data_df: OHLCV 데이터프레임
            restore_info: 원본 가격 복원 정보

        Returns:
            Signal 객체
        """
        # 최소 데이터 요구사항 확인
        min_required = self.window + 2
        if len(data_df) < min_required:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"데이터 부족: {len(data_df)} < {min_required}"
            )

        # 이동평균선 계산
        df = self.calculate_ma(data_df)

        # 하향 돌파 감지
        crossed, distance_pct = self.detect_cross_below(df)

        ma_column = f'ma_{self.window}'
        current_close = df['Close'].iloc[-1]
        current_ma = df[ma_column].iloc[-1]

        # 매수 신호: 이동평균선 하향 돌파
        if crossed:
            # 거리가 클수록 과도한 하락 → 높은 신뢰도
            # 거리가 5% 이상이면 신뢰도 1.0
            confidence = min(distance_pct / 5.0, 1.0)

            # 목표가 계산 (restore_info 있으면 실제 가격 사용)
            if restore_info:
                last_value = restore_info.get('last_value', 1.0)
                real_close = current_close * last_value
                target_price = real_close * (1 + self.profit_target)
                stop_loss_price = real_close * (1 - self.stop_loss) if self.stop_loss else None
            else:
                target_price = current_close * (1 + self.profit_target)
                stop_loss_price = current_close * (1 - self.stop_loss) if self.stop_loss else None

            return Signal(
                signal_type=SignalType.BUY,
                target_price=target_price,
                stop_loss=stop_loss_price,
                confidence=confidence,
                reason=f"평균 회귀 매수 (MA 하향 돌파, 거리: {distance_pct:.2f}%)",
                metadata={
                    'window': self.window,
                    'current_close': float(current_close),
                    'current_ma': float(current_ma),
                    'distance_pct': distance_pct,
                    'profit_target': self.profit_target,
                    'stop_loss': self.stop_loss,
                    'target_price': target_price,
                    'stop_loss_price': stop_loss_price
                }
            )

        # 홀드
        else:
            position = "상단" if current_close > current_ma else "하단"
            distance = abs(current_close - current_ma) / current_ma * 100

            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"평균선 {position} (거리: {distance:.2f}%, 돌파 대기)",
                metadata={
                    'window': self.window,
                    'current_close': float(current_close),
                    'current_ma': float(current_ma) if pd.notna(current_ma) else None
                }
            )


# 사용 예시
if __name__ == '__main__':
    # 예시 데이터 생성
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    np.random.seed(42)

    # 횡보장 시뮬레이션
    base = 100
    noise = np.random.randn(100) * 3
    close_price = base + noise

    df = pd.DataFrame({
        'Close': close_price,
        'Open': close_price * 0.99,
        'High': close_price * 1.02,
        'Low': close_price * 0.98,
        'Volume': np.random.randint(1000, 10000, 100)
    }, index=dates)

    # 전략 실행
    strategy = MeanReversionFixedTargetStrategy(
        window=5,
        profit_target=0.02,
        stop_loss=0.03
    )

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.target_price:
        print(f"Target Price: {signal.target_price:.2f}")
    if signal.stop_loss:
        print(f"Stop Loss: {signal.stop_loss:.2f}")

