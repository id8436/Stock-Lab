"""
Moving Average Cross Strategy

이동평균선 골든크로스/데드크로스를 감지하여 매매 신호를 생성합니다.

전략 개요:
- 골든크로스: 종가가 이동평균선을 상향 돌파 → 매수
- 데드크로스: 종가가 이동평균선을 하향 돌파 → 매도
- 시간 감쇠: 최근 크로스일수록 높은 신뢰도

매수 신호:
- 전일: 종가 < MA
- 당일: 종가 > MA
- 최근 10일 이내 발생

매도 신호:
- 전일: 종가 > MA
- 당일: 종가 < MA
- 최근 10일 이내 발생

특징:
- 시간 감쇠 적용 (1 / attenuation^days_ago)
- 여러 기간의 이동평균선 사용 가능 (5일, 20일, 60일 등)
- 추세 전환 초기 포착에 유리

참고:
- 원본: 없어질 것들/strategy_base/check.py의 over_average_line()
- 개선: StrategyBase 상속, 파라미터화, 신뢰도 계산
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base.strategy_base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class MovingAverageCrossStrategy(StrategyBase):
    """
    이동평균선 크로스 전략

    Parameters:
        window: 이동평균 기간 (기본 5일)
        lookback: 크로스 탐색 기간 (기본 10일)
        attenuation: 시간 감쇠 계수 (기본 1.5)
    """

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'lookback',
        'param3': 'attenuation',
    }

    PARAM_DESCRIPTIONS = {
        'window': '이동평균 기간 (일반적으로 5, 20, 60)',
        'lookback': '크로스 탐색 기간 (일반적으로 10)',
        'attenuation': '시간 감쇠 계수 (일반적으로 1.5~2.0)',
    }

    def __init__(
        self,
        window: int = 5,
        lookback: int = 10,
        attenuation: float = 1.5,
        **kwargs
    ):
        # validate_params()가 super().__init__() 내부에서 호출되므로
        # self.window 등을 super().__init__() 호출 전에 먼저 설정해야 함
        self.window = kwargs.get('window', window)
        self.lookback = kwargs.get('lookback', lookback)
        self.attenuation = kwargs.get('attenuation', attenuation)
        super().__init__(**kwargs)
        self.window = self.params.get('window', self.window)
        self.lookback = self.params.get('lookback', self.lookback)
        self.attenuation = self.params.get('attenuation', self.attenuation)

    def validate_params(self):
        """파라미터 유효성 검사"""
        assert self.window > 0, "window는 0보다 커야 합니다"
        assert self.lookback > 0, "lookback은 0보다 커야 합니다"
        assert self.attenuation > 0, "attenuation은 0보다 커야 합니다"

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

    def detect_cross(self, df: pd.DataFrame) -> tuple[Optional[str], float, int]:
        """
        골든/데드크로스 감지

        Args:
            df: MA 계산이 완료된 데이터프레임

        Returns:
            (cross_type, score, days_ago)
            - cross_type: 'golden' (골든크로스) 또는 'death' (데드크로스) 또는 None
            - score: 신호 점수 (시간 감쇠 적용)
            - days_ago: 크로스가 며칠 전인지
        """
        ma_column = f'ma_{self.window}'

        for i in range(self.lookback):
            try:
                current_close = df['Close'].iloc[-1 - i]
                prev_close = df['Close'].iloc[-2 - i]
                current_ma = df[ma_column].iloc[-1 - i]
                prev_ma = df[ma_column].iloc[-2 - i]

                # NaN 체크
                if pd.isna(current_ma) or pd.isna(prev_ma):
                    continue

                # 골든크로스: 하향 → 상향
                if current_close >= current_ma and prev_close < prev_ma:
                    score = 1.0 / (self.attenuation ** i)
                    return 'golden', score, i

                # 데드크로스: 상향 → 하향
                elif current_close < current_ma and prev_close >= prev_ma:
                    score = 1.0 / (self.attenuation ** i)
                    return 'death', score, i

            except IndexError:
                break

        return None, 0.0, 0

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        이동평균선 크로스 기반 신호 생성

        Args:
            data_df: OHLCV 데이터프레임
            restore_info: 원본 가격 복원 정보 (사용 안 함)

        Returns:
            Signal 객체
        """
        # 최소 데이터 요구사항 확인
        min_required = self.window + self.lookback + 2
        if len(data_df) < min_required:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"데이터 부족: {len(data_df)} < {min_required}"
            )

        # 이동평균선 계산
        df = self.calculate_ma(data_df)

        # 크로스 감지
        cross_type, score, days_ago = self.detect_cross(df)

        ma_column = f'ma_{self.window}'
        current_close = df['Close'].iloc[-1]
        current_ma = df[ma_column].iloc[-1]

        # 골든크로스 (매수 신호)
        if cross_type == 'golden':
            return Signal(
                signal_type=SignalType.BUY,
                confidence=min(score, 1.0),
                reason=f"골든크로스 감지 ({days_ago}일 전, {self.window}일선)",
                metadata={
                    'cross_type': 'golden',
                    'window': self.window,
                    'days_ago': days_ago,
                    'score': score,
                    'current_close': float(current_close),
                    'current_ma': float(current_ma),
                    'distance_pct': (current_close - current_ma) / current_ma * 100
                }
            )

        # 데드크로스 (매도 신호)
        elif cross_type == 'death':
            return Signal(
                signal_type=SignalType.SELL,
                confidence=min(score, 1.0),
                reason=f"데드크로스 감지 ({days_ago}일 전, {self.window}일선)",
                metadata={
                    'cross_type': 'death',
                    'window': self.window,
                    'days_ago': days_ago,
                    'score': score,
                    'current_close': float(current_close),
                    'current_ma': float(current_ma),
                    'distance_pct': (current_close - current_ma) / current_ma * 100
                }
            )

        # 크로스 없음
        else:
            # 현재 위치 정보
            if pd.notna(current_ma):
                position = "상단" if current_close > current_ma else "하단"
                distance_pct = abs(current_close - current_ma) / current_ma * 100
                reason = f"크로스 없음 (이동평균선 {position}, 거리 {distance_pct:.2f}%)"
            else:
                reason = f"크로스 없음 (최근 {self.lookback}일)"

            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=reason,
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

    # 추세가 있는 데이터 생성
    trend = np.linspace(100, 120, 100)
    noise = np.random.randn(100) * 2
    close_price = trend + noise

    df = pd.DataFrame({
        'Close': close_price,
        'Open': close_price * 0.99,
        'High': close_price * 1.01,
        'Low': close_price * 0.98,
        'Volume': np.random.randint(1000, 10000, 100)
    }, index=dates)

    # 전략 실행
    strategy = MovingAverageCrossStrategy(
        window=5,
        lookback=10,
        attenuation=1.5
    )

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.metadata:
        print(f"Window: {signal.metadata['window']}일선")
        if 'cross_type' in signal.metadata:
            print(f"Cross Type: {signal.metadata['cross_type']}")
            print(f"Days Ago: {signal.metadata['days_ago']}")

