"""
MACD Oscillator Strategy

MACD 히스토그램의 추세 전환점을 감지하여 매매 신호를 생성합니다.

매수: 하락 추세(음수)에서 상승 전환 감지
매도: 상승 추세(양수)에서 하락 전환 감지
"""

from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class MACDOscillatorStrategy(StrategyBase):
    """
    MACD Oscillator 전략

    MACD 히스토그램의 골짜기/봉우리를 감지하여 추세 전환점 포착
    """

    # 1️⃣ 기본값 정의
    DEFAULT_PARAMS = {
        'ema_short': 12,
        'ema_long': 26,
        'signal_period': 9,
        'lookback': 10,
        'attenuation': 2.0,
    }

    # 2️⃣ 스키마 정의 (자동 검증!)
    PARAM_SCHEMA = {
        'ema_short': {'type': int, 'min': 1, 'max': 50},
        'ema_long': {'type': int, 'min': 2, 'max': 200},
        'signal_period': {'type': int, 'min': 1, 'max': 50},
        'lookback': {'type': int, 'min': 1, 'max': 30},
        'attenuation': {'type': (int, float), 'min': 0.1, 'max': 10.0},
    }

    # 3️⃣ 매핑 정의 (최적화 도구용)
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

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        """MACD 계산에 필요한 최소 데이터 길이"""
        return max(self.ema_long, self.signal_period) + self.lookback + 3

    def validate_params(self):
        """파라미터 검증"""
        if self.ema_long <= self.ema_short:
            raise ValueError(
                f"ema_long({self.ema_long})은 "
                f"ema_short({self.ema_short})보다 커야 합니다"
            )

    def calculate_macd(self, df: pd.DataFrame) -> pd.DataFrame:
        """MACD 지표 계산"""
        df = df.copy()

        df['ema12'] = df['Close'].ewm(span=self.ema_short, adjust=False).mean()
        df['ema26'] = df['Close'].ewm(span=self.ema_long, adjust=False).mean()
        df['MACD'] = df['ema12'] - df['ema26']
        df['MACD_Signal'] = df['MACD'].ewm(span=self.signal_period, adjust=False).mean()
        df['MACD_Oscil'] = df['MACD'] - df['MACD_Signal']

        return df

    def detect_reversal(self, df: pd.DataFrame) -> tuple[Optional[str], float, int]:
        """추세 전환점 감지"""
        for i in range(self.lookback):
            try:
                last = df['MACD_Oscil'].iloc[-1 - i]
                before = df['MACD_Oscil'].iloc[-2 - i]
                before_2 = df['MACD_Oscil'].iloc[-3 - i]

                # 하락 추세에서 상승 전환 (매수)
                if (last > before) and (before < before_2) and (last < 0):
                    score = 1.0 / (self.attenuation ** i)
                    return 'bullish', score, i

                # 상승 추세에서 하락 전환 (매도)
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
        """MACD 오실레이터 기반 신호 생성"""

        # 최소 데이터 요구사항 확인
        min_required = self.get_required_data_length()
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
                confidence=min(score, 1.0),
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


# 테스트
if __name__ == '__main__':
    print("=" * 60)
    print("MACD Strategy 테스트")
    print("=" * 60)

    # 기본값으로 생성
    print("\n기본 파라미터:")
    strategy = MACDOscillatorStrategy()
    print(f"  ema_short: {strategy.ema_short}")
    print(f"  ema_long: {strategy.ema_long}")
    print(f"  필요 데이터 길이: {strategy.get_required_data_length()}")

    print("\n✅ 테스트 완료!")



