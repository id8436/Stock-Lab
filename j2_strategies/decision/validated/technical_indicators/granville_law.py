"""
Granville's Law Strategy (그랜빌의 법칙)

그랜빌의 8가지 법칙을 간소화한 버전

전략 개요:
- 조셉 그랜빌(Joseph Granville)의 이동평균선 매매 법칙
- 거래량과 가격의 관계를 중시
- 이동평균선과 저항선 돌파를 종합 판단

매수 신호 조건 (모두 만족):
1. 거래량 증가 (전일 대비)
2. 가격 상승 (전일 대비)
3. 종가 > 이동평균선
4. 종가 > 최근 저항선 (최고가)

매도 신호 조건 (모두 만족):
1. 거래량 감소 (전일 대비)
2. 가격 하락 (전일 대비)
3. 종가 < 이동평균선
4. 종가 < 최근 저항선

특징:
- 거래량을 중시하는 추세 추종 전략
- 강한 신호 (4가지 조건 모두 만족)
- 보수적이지만 신뢰도 높음

참고:
- 원본: 없어질 것들/strategy_base/check.py의 granville_signals()
- 개선: StrategyBase 상속, 조건별 신뢰도 계산
- 주의: 원본에 "뭔가 좀 이상하긴 하지만;;" 주석 있음 → 단순화 버전

Note:
  실제 그랜빌의 8가지 법칙은 더 복잡합니다.
  이 구현은 핵심만 추출한 간소화 버전입니다.
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class GranvilleLawStrategy(StrategyBase):
    """
    그랜빌의 법칙 (간소화 버전)

    Parameters:
        window: 이동평균/저항선 기간 (기본 20일)
    """

    PARAM_MAP = {
        'param1': 'window',
    }

    PARAM_DESCRIPTIONS = {
        'window': '이동평균선 및 저항선 계산 기간 (일반적으로 20일)',
    }

    def __init__(
        self,
        window: int = 20,
        **kwargs
    ):
        # super().__init__() 내부에서 validate_params()가 호출되므로
        # self.window를 설정하기 전에 kwargs에 병합해 params에 반영되도록 함
        kwargs.setdefault('window', window)
        super().__init__(**kwargs)
        self.window = self.params['window']

    def validate_params(self):
        """파라미터 유효성 검사"""
        assert self.window > 1, "window는 1보다 커야 합니다"

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        지표 계산

        Args:
            df: OHLCV 데이터프레임

        Returns:
            지표가 추가된 데이터프레임
        """
        df = df.copy()

        # 이동평균선
        df['moving_avg'] = df['Close'].rolling(window=self.window).mean()

        # 저항선 (최근 최고가)
        df['resistance'] = df['Close'].rolling(window=self.window).max()

        return df

    def check_conditions(self, df: pd.DataFrame) -> tuple[int, Dict[str, bool]]:
        """
        그랜빌 조건 체크

        Args:
            df: 지표 계산이 완료된 데이터프레임

        Returns:
            (signal, conditions_met)
            - signal: 1 (매수), -1 (매도), 0 (홀드)
            - conditions_met: 각 조건의 만족 여부
        """
        current = df.iloc[-1]
        prev = df.iloc[-2]

        # NaN 체크
        if pd.isna(current['moving_avg']) or pd.isna(current['resistance']):
            return 0, {}

        # 4가지 조건 체크
        conditions = {
            'volume_increase': current['Volume'] > prev['Volume'],
            'price_increase': current['Close'] > prev['Close'],
            'above_ma': current['Close'] > current['moving_avg'],
            'above_resistance': current['Close'] > current['resistance']
        }

        # 매수 신호: 4가지 모두 True
        if all(conditions.values()):
            return 1, conditions

        # 매도 조건 (모두 반대)
        sell_conditions = {
            'volume_decrease': current['Volume'] < prev['Volume'],
            'price_decrease': current['Close'] < prev['Close'],
            'below_ma': current['Close'] < current['moving_avg'],
            'below_resistance': current['Close'] < current['resistance']
        }

        # 매도 신호: 4가지 모두 True
        if all(sell_conditions.values()):
            return -1, sell_conditions

        # 홀드
        return 0, conditions

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        그랜빌 법칙 신호 생성

        Args:
            data_df: OHLCV 데이터프레임
            restore_info: 원본 가격 복원 정보 (사용 안 함)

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

        # 지표 계산
        df = self.calculate_indicators(data_df)

        # 조건 체크
        signal_value, conditions = self.check_conditions(df)

        current = df.iloc[-1]

        # 매수 신호
        if signal_value == 1:
            # 4가지 조건을 모두 만족하면 높은 신뢰도
            confidence = 0.9

            # 조건별 상세 정보
            condition_str = ", ".join([
                "거래량↑" if conditions.get('volume_increase') else "",
                "가격↑" if conditions.get('price_increase') else "",
                "MA상단" if conditions.get('above_ma') else "",
                "저항선돌파" if conditions.get('above_resistance') else ""
            ])

            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason=f"그랜빌 매수 신호 ({condition_str})",
                metadata={
                    'window': self.window,
                    'close': float(current['Close']),
                    'moving_avg': float(current['moving_avg']),
                    'resistance': float(current['resistance']),
                    'volume': float(current['Volume']),
                    'conditions': conditions
                }
            )

        # 매도 신호
        elif signal_value == -1:
            confidence = 0.9

            condition_str = "거래량↓, 가격↓, MA하단, 저항선이탈"

            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason=f"그랜빌 매도 신호 ({condition_str})",
                metadata={
                    'window': self.window,
                    'close': float(current['Close']),
                    'moving_avg': float(current['moving_avg']),
                    'resistance': float(current['resistance']),
                    'volume': float(current['Volume'])
                }
            )

        # 홀드
        else:
            # 만족한 조건 개수에 따라 메시지 생성
            satisfied = sum(1 for v in conditions.values() if v)

            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"그랜빌 조건 부분 만족 ({satisfied}/4)",
                metadata={
                    'window': self.window,
                    'close': float(current['Close']),
                    'moving_avg': float(current['moving_avg']),
                    'resistance': float(current['resistance']),
                    'conditions': conditions,
                    'satisfied_count': satisfied
                }
            )


# 사용 예시
if __name__ == '__main__':
    # 예시 데이터 생성
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    np.random.seed(42)

    # 상승 추세 데이터
    trend = np.linspace(100, 130, 100)
    noise = np.random.randn(100) * 2
    close_price = trend + noise

    df = pd.DataFrame({
        'Close': close_price,
        'Open': close_price * 0.99,
        'High': close_price * 1.01,
        'Low': close_price * 0.98,
        'Volume': np.random.randint(1000, 10000, 100) * (1 + np.random.randn(100) * 0.1)
    }, index=dates)

    # 전략 실행
    strategy = GranvilleLawStrategy(window=20)

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.metadata and 'conditions' in signal.metadata:
        print("\n조건 상세:")
        for cond, met in signal.metadata['conditions'].items():
            print(f"  {cond}: {'✓' if met else '✗'}")

