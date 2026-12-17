"""
Ichimoku Cloud Strategy (일목균형표)

아이디어 (Goichi Hosoda, 1930s):
- 5개의 선을 활용한 종합 추세 판단 지표
- Tenkan-sen (전환선): 단기 추세
- Kijun-sen (기준선): 중기 추세
- Senkou Span A/B (선행 스팬): 구름대
- Chikou Span (후행 스팬): 현재가 확인

매수 신호:
- 종가가 구름대(Kumo) 위에 위치
- Tenkan-sen > Kijun-sen (골든크로스)

매도 신호:
- 종가가 구름대 아래에 위치
- Tenkan-sen < Kijun-sen (데드크로스)

파라미터 (v2.0):
- tenkan: 전환선 기간 (기본 9)
- kijun: 기준선 기간 (기본 26)
- senkou_b: 선행 스팬 B 기간 (기본 52)

필요 데이터 길이: senkou_b + 2
"""
from typing import Optional, Dict, Any
import pandas as pd

from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType


class IchimokuCloudStrategy(StrategyBase):
    """
    일목균형표 (Ichimoku Kinko Hyo) 전략

    일본에서 개발된 종합 기술적 지표로,
    추세 방향, 지지/저항, 모멘텀을 하나의 지표로 판단.
    """
    DEFAULT_PARAMS = {
        'tenkan': 9,
        'kijun': 26,
        'senkou_b': 52,
    }

    PARAM_SCHEMA = {
        'tenkan': {'type': int, 'min': 5, 'max': 30},
        'kijun': {'type': int, 'min': 10, 'max': 60},
        'senkou_b': {'type': int, 'min': 20, 'max': 120},
    }

    PARAM_MAP = {
        'param1': 'tenkan',
        'param2': 'kijun',
        'param3': 'senkou_b',
    }

    PARAM_DESCRIPTIONS = {
        'tenkan': '전환선 기간 (일반적으로 9)',
        'kijun': '기준선 기간 (일반적으로 26)',
        'senkou_b': '선행 스팬 B 기간 (일반적으로 52)',
    }

    def __init__(self, **params):
        super().__init__(**params)

    def get_required_data_length(self) -> int:
        return self.senkou_b + 2

    def validate_params(self):
        if self.tenkan >= self.kijun:
            raise ValueError('tenkan은 kijun보다 작아야 합니다')
        if self.kijun >= self.senkou_b:
            raise ValueError('kijun은 senkou_b보다 작아야 합니다')

    def _donchian_mid(self, series: pd.Series, window: int) -> pd.Series:
        """Donchian 채널의 중간값 (일목균형표 기본 계산)"""
        return (series.rolling(window=window).max() + series.rolling(window=window).min()) / 2

    def generate_signal(
        self,
        data_df: pd.DataFrame,
        restore_info: Optional[Dict[str, Any]] = None
    ) -> Signal:
        if len(data_df) < self.get_required_data_length():
            return Signal(SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        df = data_df.copy()
        high = df['High']
        low = df['Low']
        close = df['Close']

        # 전환선 (Tenkan-sen)
        tenkan_sen = self._donchian_mid(close, self.tenkan)
        # 기준선 (Kijun-sen)
        kijun_sen = self._donchian_mid(close, self.kijun)
        # 선행 스팬 A (Senkou Span A)
        senkou_a = ((tenkan_sen + kijun_sen) / 2).shift(self.kijun)
        # 선행 스팬 B (Senkou Span B)
        senkou_b = self._donchian_mid(close, self.senkou_b).shift(self.kijun)

        # 현재 값 추출
        c = close.iloc[-1]
        t = tenkan_sen.iloc[-1]
        k = kijun_sen.iloc[-1]
        sa = senkou_a.iloc[-1]
        sb = senkou_b.iloc[-1]

        if pd.isna(sa) or pd.isna(sb):
            return Signal(SignalType.HOLD, confidence=0.0, reason='구름대 계산 불가')

        cloud_top = max(sa, sb)
        cloud_bottom = min(sa, sb)

        # 매수: 종가 > 구름대 + 전환선 > 기준선
        if c > cloud_top and t > k:
            distance = (c - cloud_top) / max(cloud_top, 1e-8)
            confidence = min(distance * 10, 1.0)
            return Signal(
                signal_type=SignalType.BUY,
                confidence=confidence,
                reason=f'구름대 상방 + TK 골든크로스',
                metadata={
                    'tenkan': float(t), 'kijun': float(k),
                    'senkou_a': float(sa), 'senkou_b': float(sb),
                    'cloud_top': float(cloud_top), 'cloud_bottom': float(cloud_bottom)
                }
            )

        # 매도: 종가 < 구름대 + 전환선 < 기준선
        if c < cloud_bottom and t < k:
            distance = (cloud_bottom - c) / max(cloud_bottom, 1e-8)
            confidence = min(distance * 10, 1.0)
            return Signal(
                signal_type=SignalType.SELL,
                confidence=confidence,
                reason=f'구름대 하방 + TK 데드크로스',
                metadata={
                    'tenkan': float(t), 'kijun': float(k),
                    'senkou_a': float(sa), 'senkou_b': float(sb),
                    'cloud_top': float(cloud_top), 'cloud_bottom': float(cloud_bottom)
                }
            )

        # 구름대 내부 또는 혼합 신호
        if c >= cloud_bottom and c <= cloud_top:
            position = '구름대 내부 (중립)'
        elif c > cloud_top:
            position = '구름대 상방 (TK 대기)'
        else:
            position = '구름대 하방 (TK 대기)'

        return Signal(
            signal_type=SignalType.HOLD,
            confidence=0.0,
            reason=position,
            metadata={
                'tenkan': float(t), 'kijun': float(k),
                'senkou_a': float(sa), 'senkou_b': float(sb)
            }
        )


if __name__ == '__main__':
    import numpy as np
    dates = pd.date_range('2024-01-01', periods=200, freq='D')
    prices = np.cumsum(np.random.randn(200)) + 100
    df = pd.DataFrame({
        'Close': prices, 'Open': prices * 0.995,
        'High': prices * 1.01, 'Low': prices * 0.99,
        'Volume': np.random.randint(1000, 5000, size=200)
    }, index=dates)
    strat = IchimokuCloudStrategy()
    print(strat.generate_signal(df))

