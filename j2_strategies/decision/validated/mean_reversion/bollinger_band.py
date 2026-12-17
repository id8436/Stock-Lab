"""
Bollinger Band Mean Reversion Strategy

핵심 아이디어:
- 종가가 하단 밴드(중심선 - k*표준편차) 아래 → 과매도 구간으로 매수 고려
- 종가가 중심선 위로 복귀하거나 상단 밴드 도달 시 청산
- stop_loss 옵션 제공

파라미터 (v2.0 Schema 기반):
- window: 밴드 계산 기간 (기본 20)
- num_std: 밴드 표준편차 배수 (기본 2.0)
- exit_std: 청산 시 기준 표준편차 (기본 0.5)
- stop_loss: 손절 비율 (예: 0.03 → -3% 손실 시 청산), None이면 사용 안 함

필요 데이터 길이: window + 5
"""
from typing import Optional, Dict, Any
import pandas as pd
import numpy as np

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class BollingerBandStrategy(StrategyBase):
    DEFAULT_PARAMS = {
        'window': 20,
        'num_std': 2.0,
        'exit_std': 0.5,
        'stop_loss': None,
    }

    PARAM_SCHEMA = {
        'window': {'type': int, 'min': 5, 'max': 200},
        'num_std': {'type': (int, float), 'min': 0.5, 'max': 5.0},
        'exit_std': {'type': (int, float), 'min': 0.1, 'max': 3.0},
        'stop_loss': {'type': (int, float, type(None)), 'min': 0.0, 'max': 1.0},
    }

    PARAM_MAP = {
        'param1': 'window',
        'param2': 'num_std',
        'param3': 'exit_std',
        'param4': 'stop_loss',
    }

    PARAM_DESCRIPTIONS = {
        'window': '밴드 계산 기간',
        'num_std': '상하 밴드 표준편차 배수',
        'exit_std': '청산 기준 표준편차 배수 (중심선 ± exit_std*sigma)',
        'stop_loss': '손절 비율 (예: 0.03 = -3%)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.window + 5

    def validate_params(self):
        if self.stop_loss is not None and self.stop_loss < 0:
            raise ValueError('stop_loss는 0 이상이어야 합니다')

    def _compute_bands(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df['mid'] = df['Close'].rolling(window=self.window).mean()
        df['std'] = df['Close'].rolling(window=self.window).std(ddof=0)
        df['upper'] = df['mid'] + self.num_std * df['std']
        df['lower'] = df['mid'] - self.num_std * df['std']
        df.dropna(inplace=True)
        return df

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = self._compute_bands(data_df)
        if df.empty:
            return Signal(SignalType.HOLD, confidence=0.0, reason='밴드 계산 불가')

        close = df['Close'].iloc[-1]
        mid = df['mid'].iloc[-1]
        std = df['std'].iloc[-1]
        lower = df['lower'].iloc[-1]
        upper = df['upper'].iloc[-1]

        # 매수: 종가가 하단 밴드 아래
        if close < lower:
            # 밴드 이탈 폭이 클수록 신뢰도 증가 (최대 1.0)
            band_delta = (lower - close) / max(std, 1e-8)
            confidence = min(band_delta / self.num_std, 1.0)
            target_price = mid  # 중심선 회귀를 목표가로 설정
            stop_price = None
            if self.stop_loss is not None:
                stop_price = close * (1 - self.stop_loss)

            return Signal(
                signal_type=SignalType.BUY,
                target_price=target_price,
                stop_loss=stop_price,
                confidence=confidence,
                reason=f'하단 밴드 이탈 (밴드폭 {band_delta:.2f}σ)',
                metadata={
                    'mid': float(mid),
                    'std': float(std),
                    'upper': float(upper),
                    'lower': float(lower),
                    'band_delta_sigma': band_delta,
                }
            )

        # 청산(매도): 중심선 위 혹은 상단 밴드 근접
        exit_level = mid + self.exit_std * std
        if close > exit_level:
            confidence = min((close - exit_level) / max(std, 1e-8), 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason='중심선 돌파 후 상단 영역 진입',
                metadata={'mid': float(mid), 'std': float(std)}
            )

        # 기본: 보유
        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason='밴드 내 정상 구간',
            metadata={'mid': float(mid), 'std': float(std)}
        )


if __name__ == '__main__':
    # 간단한 스모크 테스트
    dates = pd.date_range('2024-01-01', periods=120, freq='D')
    prices = np.cumsum(np.random.randn(120)) + 100
    df = pd.DataFrame({
        'Close': prices,
        'Open': prices * 0.995,
        'High': prices * 1.01,
        'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=120)
    }, index=dates)

    strat = BollingerBandStrategy()
    sig = strat.generate_signal(df)
    print(sig)

