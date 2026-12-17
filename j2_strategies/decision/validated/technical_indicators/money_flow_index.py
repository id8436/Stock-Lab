"""
Money Flow Index (MFI) Strategy

자금 흐름 지표를 사용하여 과매수/과매도 구간을 판단합니다.

전략 개요:
- MFI는 RSI의 거래량 버전 (Volume-weighted RSI)
- 0~100 범위의 값
- 80 이상: 과매수 (매도 고려)
- 20 이하: 과매도 (매수 고려)

계산 방식:
1. Typical Price = (High + Low + Close) / 3
2. Raw Money Flow = Typical Price × Volume
3. Positive/Negative Money Flow 구분 (TP 증가/감소)
4. Money Flow Ratio = PMF(10) / NMF(10)
5. MFI = 100 - 100 / (1 + MFR)

매수 신호:
- MFI < 30 (과매도)
- 저평가된 구간으로 판단

매도 신호:
- MFI > 70 (과매수)
- 고평가된 구간으로 판단

특징:
- 거래량을 고려하여 RSI보다 신뢰도 높음
- 횡보장에서 효과적
- 추세장에서는 오랜 기간 과매수/과매도 유지 가능

참고:
- 원본: 없어질 것들/strategy_base/check.py의 mfi()
- 개선: StrategyBase 상속, 과매수/과매도 기준 파라미터화
"""

from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class MoneyFlowIndexStrategy(StrategyBase):
    """
    MFI (Money Flow Index) 기반 과매수/과매도 전략

    Parameters:
        window: MFI 계산 기간 (기본 10일)
        oversold: 과매도 기준선 (기본 30)
        overbought: 과매수 기준선 (기본 70)
    """

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'oversold',
        'param3': 'overbought',
    }

    PARAM_DESCRIPTIONS = {
        'window': 'MFI 계산 기간 (일반적으로 10~14)',
        'oversold': '과매도 기준선 (일반적으로 20~30)',
        'overbought': '과매수 기준선 (일반적으로 70~80)',
    }

    def __init__(
        self,
        window: int = 10,
        oversold: float = 30.0,
        overbought: float = 70.0,
        **kwargs
    ):
        # super().__init__() 내부에서 validate_params()가 호출되므로
        # self.window 등을 설정하기 전에 kwargs에 병합해 params에 반영되도록 함
        kwargs.setdefault('window', window)
        kwargs.setdefault('oversold', oversold)
        kwargs.setdefault('overbought', overbought)
        super().__init__(**kwargs)
        self.window = self.params['window']
        self.oversold = self.params['oversold']
        self.overbought = self.params['overbought']

    def validate_params(self):
        """파라미터 유효성 검사"""
        assert self.window > 0, "window는 0보다 커야 합니다"
        assert 0 <= self.oversold < self.overbought <= 100, \
            "0 <= oversold < overbought <= 100 이어야 합니다"

    def calculate_mfi(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        MFI (Money Flow Index) 계산

        Args:
            df: OHLCV 데이터프레임

        Returns:
            MFI 컬럼이 추가된 데이터프레임
        """
        df = df.copy()

        # Typical Price
        df['TP'] = (df['High'] + df['Low'] + df['Close']) / 3

        # Raw Money Flow
        df['RMF'] = df['TP'] * df['Volume']

        # Positive/Negative Money Flow 구분
        df['PMF'] = 0.0
        df['NMF'] = 0.0

        for i in range(1, len(df)):
            if df['TP'].iloc[i] > df['TP'].iloc[i-1]:
                df.iloc[i, df.columns.get_loc('PMF')] = df['RMF'].iloc[i]
            else:
                df.iloc[i, df.columns.get_loc('NMF')] = df['RMF'].iloc[i]

        # Money Flow Ratio
        pmf_sum = df['PMF'].rolling(window=self.window).sum()
        nmf_sum = df['NMF'].rolling(window=self.window).sum()

        # 0으로 나누기 방지
        df['MFR'] = pmf_sum / (nmf_sum + 1e-10)

        # MFI
        df['MFI'] = 100 - 100 / (1 + df['MFR'])

        return df

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        """
        MFI 기반 신호 생성

        Args:
            data_df: OHLCV 데이터프레임
            restore_info: 원본 가격 복원 정보 (사용 안 함)

        Returns:
            Signal 객체
        """
        # 최소 데이터 요구사항 확인
        min_required = self.window + 10
        if len(data_df) < min_required:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"데이터 부족: {len(data_df)} < {min_required}"
            )

        # MFI 계산
        df = self.calculate_mfi(data_df)

        # 최신 MFI 값
        current_mfi = df['MFI'].iloc[-1]

        # NaN 체크
        if pd.isna(current_mfi):
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason="MFI 계산 실패 (NaN)"
            )

        # 과매도 구간 (매수 신호)
        if current_mfi < self.oversold:
            # 과매도 정도에 따라 신뢰도 조정
            confidence = (self.oversold - current_mfi) / self.oversold
            confidence = min(confidence, 1.0)

            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason=f"과매도 구간 (MFI: {current_mfi:.1f} < {self.oversold})",
                metadata={
                    'mfi': float(current_mfi),
                    'oversold_threshold': self.oversold,
                    'distance_from_threshold': self.oversold - current_mfi
                }
            )

        # 과매수 구간 (매도 신호)
        elif current_mfi > self.overbought:
            # 과매수 정도에 따라 신뢰도 조정
            confidence = (current_mfi - self.overbought) / (100 - self.overbought)
            confidence = min(confidence, 1.0)

            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason=f"과매수 구간 (MFI: {current_mfi:.1f} > {self.overbought})",
                metadata={
                    'mfi': float(current_mfi),
                    'overbought_threshold': self.overbought,
                    'distance_from_threshold': current_mfi - self.overbought
                }
            )

        # 중립 구간
        else:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f"중립 구간 (MFI: {current_mfi:.1f})",
                metadata={
                    'mfi': float(current_mfi),
                    'oversold_threshold': self.oversold,
                    'overbought_threshold': self.overbought
                }
            )


# 사용 예시
if __name__ == '__main__':
    # 예시 데이터 생성
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    np.random.seed(42)

    close_price = 100 + np.cumsum(np.random.randn(100) * 2)
    df = pd.DataFrame({
        'Close': close_price,
        'High': close_price * 1.02,
        'Low': close_price * 0.98,
        'Volume': np.random.randint(1000, 10000, 100)
    }, index=dates)

    # 전략 실행
    strategy = MoneyFlowIndexStrategy(
        window=10,
        oversold=30,
        overbought=70
    )

    signal = strategy.generate_signal(df)
    print(f"Signal: {signal.signal_type.value}")
    print(f"Confidence: {signal.confidence:.2%}")
    print(f"Reason: {signal.reason}")
    if signal.metadata and 'mfi' in signal.metadata:
        print(f"Current MFI: {signal.metadata['mfi']:.2f}")

