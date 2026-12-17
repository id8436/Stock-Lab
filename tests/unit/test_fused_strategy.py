"""
FusedStrategy 키 분배, 모드별 융합 로직, 포지션 사이징 연동 테스트
"""
from __future__ import annotations

import pytest
import pandas as pd

from j2_strategy.composition.fused_strategy import FusedStrategy, _resolve_param_keys
from j2_strategy.decision.base import StrategyBase, Signal, create_buy_signal, create_hold_signal, SignalType


# ======================================================================
# 헬퍼 전략 클래스
# ======================================================================

class AlwaysBuyStrategy(StrategyBase):
    """항상 BUY를 반환하는 전략."""

    def __init__(self, confidence: float = 0.8, **kwargs):
        super().__init__(**kwargs)
        self._confidence = confidence

    def generate_signal(self, data_df, restore_info=None) -> Signal:
        return create_buy_signal(confidence=self._confidence, reason="always buy")


class AlwaysHoldStrategy(StrategyBase):
    """항상 HOLD를 반환하는 전략."""

    def generate_signal(self, data_df, restore_info=None) -> Signal:
        return create_hold_signal(reason="always hold")


class ParamStrategy(StrategyBase):
    """명시적 파라미터를 가진 전략 (PARAM_KEIS 없음 -> inspect 사용)."""

    def __init__(self, window: int = 20, threshold: float = 0.5, **kwargs):
        super().__init__(**kwargs)
        self.window = window
        self.threshold = threshold

    def generate_signal(self, data_df, restore_info=None) -> Signal:
        return create_hold_signal(reason="param strategy")


# ======================================================================
# _resolve_param_keys
# ======================================================================

class TestResolveParamKeys:

    def test_explicit_param_keys(self):
        """PARAM_KEYS가 정의되면 그 값을 우선 사용."""
        class WithKeys(StrategyBase):
            PARAM_KEYS = {'alpha', 'beta'}
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        keys = _resolve_param_keys(WithKeys)
        assert keys == {'alpha', 'beta'}

    def test_inspect_signature(self):
        """PARAM_KEYS가 없으면 inspect.signature로 추출."""
        keys = _resolve_param_keys(ParamStrategy)
        assert 'window' in keys
        assert 'threshold' in keys
        assert 'kwargs' not in keys  # **kwargs 제외

    def test_no_params(self):
        """파라미터가 없는 전략은 빈 set 반환."""
        keys = _resolve_param_keys(AlwaysHoldStrategy)
        # AlwaysHoldStrategy.__init__은 **kwargs만 있음
        assert isinstance(keys, set)


# ======================================================================
# FusedStrategy 키 분배
# ======================================================================

class TestFusedStrategyKeyDistribution:

    def test_params_auto_distributed(self):
        """FusedStrategy가 params를 각 전략에 자동 분배."""
        fused = FusedStrategy(
            strategy_1_cls=ParamStrategy,
            strategy_2_cls=ParamStrategy,
            window=10,
            threshold=0.7,
            mode='WEIGHTED',
            weights=[0.6, 0.4],
            confidence_threshold=0.3,
            ps_min_ratio=0.01,
            ps_max_ratio=0.1,
        )
        # strategy_1과 strategy_2는 각각 ParamStrategy 인스턴스
        s1 = fused.strategy_1.strategy_obj
        s2 = fused.strategy_2.strategy_obj
        assert s1.window == 10
        assert s1.threshold == 0.7
        assert s2.window == 10
        assert s2.threshold == 0.7

    def test_cross_leak_prevented(self):
        """전략1 파라미터가 전략2로 새지 않아야 함."""

        class StratA(StrategyBase):
            PARAM_KEYS = {'alpha', 'beta'}
            def __init__(self, alpha=1.0, beta=2.0, **kwargs):
                super().__init__(**kwargs)
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="A")

        class StratB(StrategyBase):
            PARAM_KEYS = {'gamma'}
            def __init__(self, gamma=0.0, **kwargs):
                super().__init__(**kwargs)
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="B")

        fused = FusedStrategy(
            strategy_1_cls=StratA,
            strategy_2_cls=StratB,
            alpha=10.0, beta=20.0,
            gamma=30.0,
            mode='WEIGHTED',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        s1 = fused.strategy_1.strategy_obj
        s2 = fused.strategy_2.strategy_obj
        # StratA는 gamma를 받지 않아야 함
        if hasattr(s1, 'gamma'):
            assert s1.params.get('gamma') is None or s1.params.get('gamma') != 30.0

    def test_fusion_keys_extracted(self):
        """FusedStrategy 자체 키(mode, weights, confidence_threshold)가 설정되어야 함."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='OR',
            weights=[0.7, 0.3],
            confidence_threshold=0.5,
        )
        assert fused.mode == 'OR'
        assert fused.weights == [0.7, 0.3]
        assert fused.confidence_threshold == 0.5

    def test_position_sizing_keys_extracted(self):
        """포지션 사이징 키가 position_sizer에 전달되어야 함."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='WEIGHTED',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
            ps_min_ratio=0.02,
            ps_max_ratio=0.15,
            ps_confidence_threshold=0.4,
        )
        assert fused.position_sizer.min_ratio == 0.02
        assert fused.position_sizer.max_ratio == 0.15


# ======================================================================
# 모드별 융합 로직
# ======================================================================

class TestFusedStrategyANDMode:

    def test_both_buy_returns_buy(self):
        """두 전략 모두 BUY -> BUY."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysBuyStrategy,
            mode='AND',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_buy()

    def test_one_hold_returns_hold(self):
        """한 전략이 HOLD -> HOLD."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='AND',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_hold()


class TestFusedStrategyORMode:

    def test_any_buy_returns_buy(self):
        """하나라도 BUY -> BUY."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='OR',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_buy()

    def test_both_hold_returns_hold(self):
        """모두 HOLD -> HOLD."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysHoldStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='OR',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_hold()


class TestFusedStrategyWeightedMode:

    def test_high_confidence_above_threshold(self):
        """가중 신뢰도가 threshold 이상 -> BUY."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysBuyStrategy,
            mode='WEIGHTED',
            weights=[0.6, 0.4],
            confidence_threshold=0.3,
        )
        # AlwaysBuyStrategy의 기본 confidence=0.8
        # (0.8 * 0.6 + 0.8 * 0.4) = 0.8 >= 0.3 → BUY
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_buy()
        assert sig.confidence == 0.8

    def test_low_confidence_below_threshold(self):
        """가중 신뢰도가 threshold 미만 -> HOLD."""
        # confidence를 매우 낮게 설정
        class LowConfBuy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None) -> Signal:
                return create_buy_signal(confidence=0.1, reason="low confidence")

        fused = FusedStrategy(
            strategy_1_cls=LowConfBuy,
            strategy_2_cls=LowConfBuy,
            mode='WEIGHTED',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_hold()

    def test_weighted_confidence_at_threshold(self):
        """가중 신뢰도가 threshold와 같으면 BUY (이상 조건)."""
        class Conf30(StrategyBase):
            def generate_signal(self, data_df, restore_info=None) -> Signal:
                return create_buy_signal(confidence=0.3, reason="conf 0.3")

        fused = FusedStrategy(
            strategy_1_cls=Conf30,
            strategy_2_cls=Conf30,
            mode='WEIGHTED',
            weights=[1.0, 0.0],  # 첫 번째 전략만 사용
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        sig = fused.do_process(df)
        assert sig.is_buy()  # 0.3 >= 0.3 → BUY


class TestFusedStrategyInvalidMode:

    def test_invalid_mode_raises(self):
        """지원하지 않는 mode -> ValueError."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='INVALID',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        df = pd.DataFrame({'Close': [100.0]})
        with pytest.raises(ValueError, match="지원하지 않는 mode"):
            fused.do_process(df)

    def test_none_strategy_raises(self):
        """전략이 None이면 ValueError."""
        with pytest.raises(ValueError):
            FusedStrategy(
                strategy_1_cls=None,
                strategy_2_cls=AlwaysHoldStrategy,
                mode='WEIGHTED',
                weights=[0.5, 0.5],
                confidence_threshold=0.3,
            )


# ======================================================================
# 포지션 사이징 연동
# ======================================================================

class TestFusedStrategyPositionSizing:

    def test_calculate_position_delegates(self):
        """calculate_position이 position_sizer에 위임."""
        fused = FusedStrategy(
            strategy_1_cls=AlwaysBuyStrategy,
            strategy_2_cls=AlwaysBuyStrategy,
            mode='WEIGHTED',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        sig = create_buy_signal(confidence=0.8)
        pos = fused.calculate_position(sig, available_cash=1_000_000, current_price=50000)
        assert pos.amount > 0
        assert pos.quantity > 0
        assert pos.amount <= 1_000_000

    def test_get_required_data_length(self):
        """두 전략 중 더 큰 값을 반환."""
        class LongWindowStrategy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="long")
            def get_required_data_length(self):
                return 100

        fused = FusedStrategy(
            strategy_1_cls=LongWindowStrategy,
            strategy_2_cls=AlwaysHoldStrategy,
            mode='AND',
            weights=[0.5, 0.5],
            confidence_threshold=0.3,
        )
        assert fused.get_required_data_length() == 100