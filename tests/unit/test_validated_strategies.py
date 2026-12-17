"""
검증된(validated) 전략 일괄 테스트

validated/ 아래 모든 전략을 instantiate하고 mock OHLCV 데이터로
generate_signal()이 예외 없이 Signal을 반환하는지 확인합니다.
"""
from __future__ import annotations

import pytest
import pandas as pd

from j2_strategy.decision.base import Signal, SignalType


# ======================================================================
# 모든 validated 전략 클래스 목록 (새 전략 추가 시 이곳에 등록)
# ======================================================================

VALIDATED_STRATEGIES = []

# trend_following
from j2_strategy.decision.validated.trend_following.moving_average import MovingAverageCrossStrategy
VALIDATED_STRATEGIES.append(MovingAverageCrossStrategy)

from j2_strategy.decision.validated.trend_following.atr_trailing_stop import ATRTrailingStopStrategy
VALIDATED_STRATEGIES.append(ATRTrailingStopStrategy)

from j2_strategy.decision.validated.trend_following.donchian_channel import DonchianChannelBreakoutStrategy
VALIDATED_STRATEGIES.append(DonchianChannelBreakoutStrategy)

from j2_strategy.decision.validated.trend_following.ichimoku_cloud import IchimokuCloudStrategy
VALIDATED_STRATEGIES.append(IchimokuCloudStrategy)

from j2_strategy.decision.validated.trend_following.parabolic_sar import ParabolicSARStrategy
VALIDATED_STRATEGIES.append(ParabolicSARStrategy)

from j2_strategy.decision.validated.trend_following.supertrend import SuperTrendStrategy
VALIDATED_STRATEGIES.append(SuperTrendStrategy)

# mean_reversion
from j2_strategy.decision.validated.mean_reversion.bollinger_band import BollingerBandStrategy
VALIDATED_STRATEGIES.append(BollingerBandStrategy)

# momentum
from j2_strategy.decision.validated.momentum.rsi_momentum import RSIMomentumStrategy
VALIDATED_STRATEGIES.append(RSIMomentumStrategy)

from j2_strategy.decision.validated.momentum.rsi_ma_confluence import RSIMovingAverageConfluenceStrategy
VALIDATED_STRATEGIES.append(RSIMovingAverageConfluenceStrategy)

from j2_strategy.decision.validated.momentum.stoch_rsi import StochasticRSIStrategy
VALIDATED_STRATEGIES.append(StochasticRSIStrategy)

from j2_strategy.decision.validated.momentum.williams_r import WilliamsRStrategy
VALIDATED_STRATEGIES.append(WilliamsRStrategy)

# technical_indicators
from j2_strategy.decision.validated.technical_indicators.macd_oscillator import MACDOscillatorStrategy
VALIDATED_STRATEGIES.append(MACDOscillatorStrategy)

from j2_strategy.decision.validated.technical_indicators.money_flow_index import MoneyFlowIndexStrategy
VALIDATED_STRATEGIES.append(MoneyFlowIndexStrategy)

from j2_strategy.decision.validated.technical_indicators.volume_profile import VolumeProfileStrategy
VALIDATED_STRATEGIES.append(VolumeProfileStrategy)

from j2_strategy.decision.validated.technical_indicators.granville_law import GranvilleLawStrategy
VALIDATED_STRATEGIES.append(GranvilleLawStrategy)

# volatility
from j2_strategy.decision.validated.volatility.bollinger_breakout import BollingerBandBreakoutStrategy
VALIDATED_STRATEGIES.append(BollingerBandBreakoutStrategy)

from j2_strategy.decision.validated.volatility.keltner_channel import KeltnerChannelStrategy
VALIDATED_STRATEGIES.append(KeltnerChannelStrategy)


# ======================================================================
# Mock OHLCV 데이터 (모든 전략이 통과할 수 있는 충분한 길이)
# ======================================================================

@pytest.fixture(scope="module")
def long_ohlcv() -> pd.DataFrame:
    """200개 분봉 데이터 (모든 전략의 최소 요구 길이 충족)."""
    idx = pd.date_range('2024-01-01', periods=200, freq='1min', name='Time')
    # 추세 있는 데이터 (전략이 시그널을 낼 수 있도록)
    base = 100.0
    closes = []
    for i in range(200):
        # 상승 추세 + 약간의 노이즈
        trend = i * 0.2
        noise = (i % 10) * 0.5
        closes.append(base + trend + noise)
    return pd.DataFrame({
        'Open': closes,
        'High': [c + 2 + (i % 5) for i, c in enumerate(closes)],
        'Low': [c - 2 - (i % 5) for i, c in enumerate(closes)],
        'Close': closes,
        'Volume': [1000 + (i % 20) * 100 for i in range(200)],
    }, index=idx)


# ======================================================================
# 개별 전략 테스트
# ======================================================================

class TestValidatedStrategiesInstantiation:
    """모든 전략이 기본 파라미터로 인스턴스 생성 가능."""

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_instantiate_with_defaults(self, strategy_cls):
        """기본 파라미터로 인스턴스 생성."""
        try:
            instance = strategy_cls()
            assert instance is not None
        except Exception as e:
            pytest.fail(f"{strategy_cls.__name__} 기본 생성 실패: {e}")

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_instantiate_with_explicit_params(self, strategy_cls):
        """명시적 파라미터로 인스턴스 생성."""
        try:
            # 각 전략의 DEFAULT_PARAMS 참고하여 파라미터 전달
            explicit_params = {}
            for key in getattr(strategy_cls, 'DEFAULT_PARAMS', {}):
                explicit_params[key] = strategy_cls.DEFAULT_PARAMS[key]
            instance = strategy_cls(**explicit_params)
            assert instance is not None
        except Exception as e:
            pytest.fail(f"{strategy_cls.__name__} 명시 파라미터 생성 실패: {e}")


class TestValidatedStrategiesGenerateSignal:
    """모든 전략이 generate_signal()을 정상 실행."""

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_generate_signal_returns_signal(self, strategy_cls, long_ohlcv):
        """generate_signal()이 Signal 객체를 반환."""
        instance = strategy_cls()
        try:
            signal = instance.generate_signal(long_ohlcv)
        except Exception as e:
            pytest.fail(f"{strategy_cls.__name__}.generate_signal() 실패: {e}")
        assert isinstance(signal, Signal), (
            f"{strategy_cls.__name__}가 Signal이 아닌 {type(signal)} 반환"
        )
        assert signal.signal_type in SignalType, (
            f"{strategy_cls.__name__}의 signal_type이 유효하지 않음"
        )

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_generate_signal_valid_type(self, strategy_cls, long_ohlcv):
        """SignalType이 허용된 값 중 하나여야 함."""
        instance = strategy_cls()
        signal = instance.generate_signal(long_ohlcv)
        assert signal.signal_type in [
            SignalType.BUY, SignalType.SELL,
            SignalType.HOLD, SignalType.STRONG_BUY, SignalType.STRONG_SELL,
        ], f"{strategy_cls.__name__}: 유효하지 않은 signal_type"


class TestValidatedStrategiesRequiredData:
    """모든 전략의 get_required_data_length() 검증."""

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_required_data_length_positive(self, strategy_cls):
        """get_required_data_length()가 양수를 반환."""
        instance = strategy_cls()
        length = instance.get_required_data_length()
        assert isinstance(length, int), f"{strategy_cls.__name__}: 정수가 아님"
        assert length >= 1, f"{strategy_cls.__name__}: 1 미만"


class TestValidatedStrategiesName:
    """모든 전략에 name이 지정되어 있는지 확인."""

    @pytest.mark.parametrize("strategy_cls", VALIDATED_STRATEGIES, ids=lambda cls: cls.__name__)
    def test_strategy_has_name(self, strategy_cls):
        """strategy.name이 비어있지 않아야 함."""
        instance = strategy_cls()
        assert instance.name, f"{strategy_cls.__name__}: name이 비어 있음"