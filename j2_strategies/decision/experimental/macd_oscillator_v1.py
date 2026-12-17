"""
MACD Oscillator Strategy

MACD 오실레이터(히스토그램)의 추세 전환점을 감지하여 매매 신호를 생성합니다.

전략 개요:
- MACD Line = EMA(12) - EMA(26)
- Signal Line = EMA(9) of MACD
- MACD Oscillator = MACD Line - Signal Line

매수 신호:
- 하락 추세(음수)에서 상승 전환 감지
- 조건: 전전일 > 전일(골짜기) < 당일 & 오실레이터 < 0

매도 신호:
- 상승 추세(양수)에서 하락 전환 감지
- 조건: 전전일 < 전일(봉우리) > 당일 & 오실레이터 > 0

특징:
- 시간 감쇠: 최근 신호일수록 높은 가중치 (1/2^days_ago)
- 10일 이내의 전환점만 탐색
- EMA(지수이동평균) 사용으로 최근 데이터에 더 민감

참고:
- 원본: 없어질 것들/strategy_base/check.py의 macd_score()
- 개선: StrategyBase 상속, 타입 힌트 추가, 파라미터화
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base.strategy_base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class MACDOscillatorStrategy(StrategyBase):
    """
    MACD 오실레이터 추세 전환 전략 (v2.0)

    Parameters:
        ema_short: 단기 EMA 기간 (기본 12)
        ema_long: 장기 EMA 기간 (기본 26)
        signal_period: Signal Line 기간 (기본 9)
        lookback: 전환점 탐색 기간 (기본 10일)
        attenuation: 시간 감쇠 계수 (기본 2.0)
    """

    # ⭐ v2.0: 기본값 중앙 관리
    DEFAULT_PARAMS = {
        'ema_short': 12,
        'ema_long': 26,
        'signal_period': 9,
        'lookback': 10,
        'attenuation': 2.0,
    }

    # ⭐ v2.0: 자동 검증 스키마
    PARAM_SCHEMA = {
        'ema_short': {'type': int, 'min': 1, 'max': 50},
        'ema_long': {'type': int, 'min': 2, 'max': 200},
        'signal_period': {'type': int, 'min': 1, 'max': 50},
        'lookback': {'type': int, 'min': 1, 'max': 30},
        'attenuation': {'type': (int, float), 'min': 0.1, 'max': 10.0},
    }

    PARAM_MAP = {
        'param1': 'ema_short',
        'param2': 'ema_long',
        'param3': 'signal_period',
        'param4': 'lookback',
        'param5': 'attenuation',
    }

    PARAM_DESCRIPTIONS = {
        'ema_short': '단기 EMA 기간 (일반적으로 12)',
        'ema_long': '장기 EMA 기간 (일반적으로 26)',
        'signal_period': 'Signal Line 기간 (일반적으로 9)',
        'lookback': '전환점 탐색 기간 (일반적으로 10)',
        'attenuation': '시간 감쇠 계수 (2.0 = 하루 지날 때마다 절반)',
    }

    # ⭐ v2.0: __init__ 간소화 (25줄 → 2줄!)
    def __init__(self, **params):
        super().__init__(**params)

    # ⭐ v2.0: 필요 데이터 길이 계산
    def get_required_data_length(self) -> int:
        return max(self.ema_long, self.signal_period) + self.lookback + 3

    # ⭐ v2.0: 추가 검증만 (기본 검증은 스키마가 자동 처리)
    def validate_params(self):
        """파라미터 유효성 검사"""
        if self.ema_long <= self.ema_short:
            raise ValueError(
                f"ema_long({self.ema_long})은 "
                f"ema_short({self.ema_short})보다 커야 합니다"
            )

    def calculate_macd(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        MACD 지표 계산

        Args:
            df: OHLCV 데이터프레임

        Returns:
            MACD 컬럼이 추가된 데이터프레임
        """
        df = df.copy()

        # 지수이동평균 계산
        # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Close'로 사용해야 함
        df['ema12'] = df['Close'].ewm(span=self.ema_short, adjust=False).mean()
        df['ema26'] = df['Close'].ewm(span=self.ema_long, adjust=False).mean()

        # MACD Line
        df['MACD'] = df['ema12'] - df['ema26']

        # Signal Line
        df['MACD_Signal'] = df['MACD'].ewm(span=self.signal_period, adjust=False).mean()

        # MACD Oscillator (Histogram)
        df['MACD_Oscil'] = df['MACD'] - df['MACD_Signal']

        return df

    def detect_reversal(self, df: pd.DataFrame) -> tuple[Optional[str], float, int]:
        """
        추세 전환점 감지

        Args:
            df: MACD 계산이 완료된 데이터프레임

        Returns:
            (signal_type, score, days_ago)
            - signal_type: 'bullish' (상승 전환) 또는 'bearish' (하락 전환) 또는 None
            - score: 신호 점수 (시간 감쇠 적용)
            - days_ago: 전환점이 며칠 전인지
        """
        for i in range(self.lookback):
            try:
                last = df['MACD_Oscil'].iloc[-1 - i]
                before = df['MACD_Oscil'].iloc[-2 - i]
                before_2 = df['MACD_Oscil'].iloc[-3 - i]

                # 하락 추세에서 상승 전환 (매수 신호)
                if (last > before) and (before < before_2) and (last < 0):
                    score = 1.0 / (self.attenuation ** i)
                    return 'bullish', score, i

                # 상승 추세에서 하락 전환 (매도 신호)
                elif (last < before) and (before > before_2) and (last > 0):
                    score = 1.0 / (self.attenuation ** i)
                    return 'bearish', score, i

            except IndexError:
                break

        return None, 0.0, 0

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        MACD 오실레이터 기반 신호 생성

        Args:
            data_df: OHLCV 데이터프레임 (정규화된 데이터)
            restore_info: 원본 가격 복원 정보 (사용 안 함)

        Returns:
            Signal 객체
        """
        # 최소 데이터 요구사항 확인
        min_required = max(self.ema_long, self.signal_period) + self.lookback + 3
        if len(data_df) < min_required:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"데이터 부족: {len(data_df)} < {min_required}"
            )

        # MACD 계산
        df = self.calculate_macd(data_df)

        # 추세 전환 감지
        reversal_type, score, days_ago = self.detect_reversal(df)

        if reversal_type == 'bullish':
            return Signal(
                signal_type=SignalType.BUY,
                confidence=min(score, 1.0),  # 최대 1.0
                reason=f"MACD 상승 전환 감지 ({days_ago}일 전, 점수: {score:.3f})",
                metadata={
                    'macd': float(df['MACD'].iloc[-1]),
                    'macd_signal': float(df['MACD_Signal'].iloc[-1]),
                    'macd_oscil': float(df['MACD_Oscil'].iloc[-1]),
                    'days_ago': days_ago,
                    'score': score
                }
            )

        elif reversal_type == 'bearish':
            return Signal(
                signal_type=SignalType.SELL,
                confidence=min(score, 1.0),
                reason=f"MACD 하락 전환 감지 ({days_ago}일 전, 점수: {score:.3f})",
                metadata={
                    'macd': float(df['MACD'].iloc[-1]),
                    'macd_signal': float(df['MACD_Signal'].iloc[-1]),
                    'macd_oscil': float(df['MACD_Oscil'].iloc[-1]),
                    'days_ago': days_ago,
                    'score': score
                }
            )

        else:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"전환 신호 없음 (최근 {self.lookback}일)",
                metadata={
                    'macd': float(df['MACD'].iloc[-1]),
                    'macd_signal': float(df['MACD_Signal'].iloc[-1]),
                    'macd_oscil': float(df['MACD_Oscil'].iloc[-1]),
                }
            )


# 사용 예시
if __name__ == '__main__':
    # 예시 데이터 생성 (실제로는 j1에서 가져옴)
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    df = pd.DataFrame({
        'Close': np.cumsum(np.random.randn(100)) + 100,
        'Open': np.cumsum(np.random.randn(100)) + 100,
        'High': np.cumsum(np.random.randn(100)) + 102,
        'Low': np.cumsum(np.random.randn(100)) + 98,
        'Volume': np.random.randint(1000, 10000, 100)
    }, index=dates)

    # 전략 실행
    strategy = MACDOscillatorStrategy(
        ema_short=12,
        ema_long=26,
        signal_period=9,
        lookback=10
    )

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.metadata:
        print(f"MACD: {signal.metadata['macd']:.4f}")
        print(f"Signal: {signal.metadata['macd_signal']:.4f}")
        print(f"Histogram: {signal.metadata['macd_oscil']:.4f}")

