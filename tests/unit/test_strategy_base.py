"""
StrategyBase 파라미터 처리, 검증, SimpleStrategy 래핑 단위 테스트
"""
from __future__ import annotations

import pytest
import pandas as pd

from j2_strategy.decision.base import (
    StrategyBase, SimpleStrategy,
    Signal, SignalType,
    create_buy_signal, create_hold_signal,
)


class TestStrategyBaseParams:
    """StrategyBase 파라미터 처리."""

    def test_default_params_merged(self):
        """DEFAULT_PARAMS가 자동 병합되어야 함."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20, 'threshold': 0.02}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        assert s.params['window'] == 20
        assert s.params['threshold'] == 0.02
        assert s.name == 'MyStrategy'

    def test_init_overrides_defaults(self):
        """__init__ 인자가 DEFAULT_PARAMS를 오버라이드."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20, 'threshold': 0.02}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(window=10)
        assert s.params['window'] == 10
        assert s.params['threshold'] == 0.02  # 기본값 유지

    def test_custom_name(self):
        """name 인자로 전략 이름 지정 가능."""
        class MyStrategy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(name="custom_name")
        assert s.name == "custom_name"

    def test_get_params_returns_copy(self):
        """get_params()가 사본을 반환해야 함."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'x': 1}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        cp = s.get_params()
        cp['x'] = 99
        assert s.params['x'] == 1  # 원본 불변

    def test_set_param(self):
        """set_param()으로 런타임 파라미터 변경."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'x': 1}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        s.set_param('x', 42)
        assert s.params['x'] == 42


class TestParamMap:
    """PARAM_MAP 변환 (param1 → 실제 이름)."""

    def test_param_map_conversion(self):
        """param1/param2가 PARAM_MAP에 따라 실제 이름으로 변환."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'ema_short': 12, 'ema_long': 26}
            PARAM_MAP = {'param1': 'ema_short', 'param2': 'ema_long'}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(param1=5, param2=10)
        assert s.params['ema_short'] == 5
        assert s.params['ema_long'] == 10

    def test_param_map_and_direct_names_coexist(self):
        """실제 이름과 param1이 동시에 전달되면 실제 이름 우선."""
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_MAP = {'param1': 'window'}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(param1=5, window=10)
        assert s.params['window'] == 10  # 실제 이름 우선


class TestParamSchema:
    """PARAM_SCHEMA 기반 타입/범위 검증."""

    def test_type_check_pass(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(window=10)  # int → OK
        assert s.params['window'] == 10

    def test_type_check_fail(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        with pytest.raises(TypeError):
            MyStrategy(window="not_int")

    def test_min_check_pass(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int, 'min': 1}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        MyStrategy(window=1)  # min=1 → OK

    def test_min_check_fail(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int, 'min': 1}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        with pytest.raises(ValueError):
            MyStrategy(window=0)  # min=1 위반

    def test_max_check_fail(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int, 'max': 200}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        with pytest.raises(ValueError):
            MyStrategy(window=201)


class TestValidateParams:
    """validate_params() 오버라이드."""

    def test_custom_validation_pass(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'short': 5, 'long': 20}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

            def validate_params(self):
                if self.params.get('short', 0) >= self.params.get('long', 0):
                    raise ValueError("short must be < long")

        MyStrategy(short=10, long=30)  # OK

    def test_custom_validation_fail(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'short': 5, 'long': 20}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

            def validate_params(self):
                if self.params.get('short', 0) >= self.params.get('long', 0):
                    raise ValueError("short must be < long")

        with pytest.raises(ValueError, match="short must be < long"):
            MyStrategy(short=30, long=10)


class TestGetRequiredDataLength:
    """get_required_data_length() 기본값 및 오버라이드."""

    def test_default_is_one(self):
        class MyStrategy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        assert s.get_required_data_length() == 1

    def test_overridden(self):
        class MyStrategy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

            def get_required_data_length(self):
                return 50

        s = MyStrategy()
        assert s.get_required_data_length() == 50


class TestGetAttr:
    """__getattr__로 params 접근."""

    def test_param_via_getattr(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        assert s.window == 20

    def test_param_via_getattr_override(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy(window=99)
        assert s.window == 99

    def test_getattr_raises_on_missing(self):
        class MyStrategy(StrategyBase):
            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        with pytest.raises(AttributeError):
            _ = s.nonexistent


class TestGetParamInfo:
    """get_param_info() 클래스 메서드."""

    def test_returns_schema_for_default_params(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'window': 20}
            PARAM_SCHEMA = {'window': {'type': int}}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        info = MyStrategy.get_param_info()
        assert 'window' in info
        assert info['window'] == {'type': int}

    def test_includes_param_map_values(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'ema_short': 12}
            PARAM_MAP = {'param1': 'ema_short'}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        info = MyStrategy.get_param_info()
        assert 'ema_short' in info


class TestSimpleStrategy:
    """SimpleStrategy 함수 기반 전략 래핑."""

    def test_function_wrapping(self):
        """함수를 SimpleStrategy로 래핑하고 generate_signal 호출."""

        def my_logic(data_df, restore_info, **params) -> Signal:
            return create_buy_signal(
                target_price=params.get('target', 100.0),
                confidence=0.8,
                reason="custom logic",
            )

        s = SimpleStrategy(my_logic, target=150.0)
        df = pd.DataFrame({'Close': [100.0]})
        sig = s.generate_signal(df)
        assert sig.is_buy()
        assert sig.target_price == 150.0
        assert sig.confidence == 0.8

    def test_function_error_returns_hold(self):
        """함수에서 예외 발생 시 HOLD 반환."""

        def broken_logic(data_df, restore_info, **params) -> Signal:
            raise ValueError("something broke")

        s = SimpleStrategy(broken_logic)
        df = pd.DataFrame({'Close': [100.0]})
        sig = s.generate_signal(df)
        assert sig.is_hold()
        assert "전략 오류" in sig.reason

    def test_str_representation(self):
        class MyStrategy(StrategyBase):
            DEFAULT_PARAMS = {'x': 1}

            def generate_signal(self, data_df, restore_info=None):
                return create_hold_signal(reason="test")

        s = MyStrategy()
        assert "MyStrategy" in str(s)
        assert "x=1" in str(s)