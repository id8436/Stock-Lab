"""
Signal / SignalType / factory 함수 단위 테스트
"""
from __future__ import annotations

import pytest

from j2_strategy.decision.base import (
    Signal, SignalType,
    create_buy_signal, create_sell_signal, create_hold_signal,
)


class TestSignalType:
    """SignalType enum 불변성 검증."""

    def test_allowed_values(self):
        """AI_SPEC §4: 허용되는 SignalType 값 검증."""
        expected = {"BUY", "SELL", "HOLD", "STRONG_BUY", "STRONG_SELL"}
        actual = {m.name for m in SignalType}
        assert actual == expected, f"SignalType 값 변경됨: {actual ^ expected}"

    def test_values_unchanged(self):
        """각 SignalType의 value가 변경되지 않아야 함."""
        assert SignalType.BUY.value == "buy"
        assert SignalType.SELL.value == "sell"
        assert SignalType.HOLD.value == "hold"
        assert SignalType.STRONG_BUY.value == "strong_buy"
        assert SignalType.STRONG_SELL.value == "strong_sell"


class TestSignal:
    """Signal 데이터 클래스 기본 동작."""

    def test_create_with_minimal_params(self):
        """최소 파라미터로 Signal 생성 가능."""
        sig = Signal(signal_type=SignalType.BUY)
        assert sig.signal_type == SignalType.BUY
        assert sig.target_price is None
        assert sig.stop_loss is None
        assert sig.confidence == 0.0
        assert sig.reason == ""
        assert sig.metadata is None

    def test_create_with_all_params(self):
        """모든 파라미터로 Signal 생성."""
        sig = Signal(
            signal_type=SignalType.STRONG_SELL,
            target_price=50000.0,
            stop_loss=51000.0,
            confidence=0.85,
            reason="strong bearish divergence",
            metadata={"indicator": "RSI", "value": 75},
        )
        assert sig.signal_type == SignalType.STRONG_SELL
        assert sig.target_price == 50000.0
        assert sig.confidence == 0.85

    def test_is_buy(self):
        """BUY 계열 시그널 식별."""
        assert Signal(signal_type=SignalType.BUY).is_buy() is True
        assert Signal(signal_type=SignalType.STRONG_BUY).is_buy() is True
        assert Signal(signal_type=SignalType.SELL).is_buy() is False
        assert Signal(signal_type=SignalType.HOLD).is_buy() is False

    def test_is_sell(self):
        """SELL 계열 시그널 식별."""
        assert Signal(signal_type=SignalType.SELL).is_sell() is True
        assert Signal(signal_type=SignalType.STRONG_SELL).is_sell() is True
        assert Signal(signal_type=SignalType.BUY).is_sell() is False
        assert Signal(signal_type=SignalType.HOLD).is_sell() is False

    def test_is_hold(self):
        """HOLD 시그널 식별."""
        assert Signal(signal_type=SignalType.HOLD).is_hold() is True
        assert Signal(signal_type=SignalType.BUY).is_hold() is False
        assert Signal(signal_type=SignalType.SELL).is_hold() is False

    def test_confidence_range(self):
        """confidence는 [0.0, 1.0] 범위 권장 (AI_SPEC §4)."""
        sig = Signal(signal_type=SignalType.BUY, confidence=0.5)
        assert 0.0 <= sig.confidence <= 1.0
        # 범위를 벗어나도 생성은 허용 (정책 문서화)
        sig_out = Signal(signal_type=SignalType.BUY, confidence=1.5)
        assert sig_out.confidence == 1.5


class TestCreateBuySignal:
    """create_buy_signal 팩토리."""

    def test_basic_buy(self):
        sig = create_buy_signal(target_price=60000.0, confidence=0.7, reason="golden cross")
        assert sig.signal_type == SignalType.BUY
        assert sig.target_price == 60000.0
        assert sig.confidence == 0.7
        assert sig.reason == "golden cross"

    def test_buy_without_target_price(self):
        sig = create_buy_signal(confidence=0.5, reason="momentum")
        assert sig.signal_type == SignalType.BUY
        assert sig.target_price is None

    def test_buy_metadata_from_kwargs(self):
        sig = create_buy_signal(target_price=100.0, confidence=0.8, rsi=30, macd="bullish")
        assert sig.metadata == {"rsi": 30, "macd": "bullish"}


class TestCreateSellSignal:
    """create_sell_signal 팩토리."""

    def test_basic_sell(self):
        sig = create_sell_signal(confidence=0.6, reason="death cross")
        assert sig.signal_type == SignalType.SELL
        assert sig.confidence == 0.6
        assert sig.reason == "death cross"

    def test_sell_metadata_from_kwargs(self):
        sig = create_sell_signal(confidence=0.9, reason="overbought", rsi=75)
        assert sig.metadata == {"rsi": 75}


class TestCreateHoldSignal:
    """create_hold_signal 팩토리."""

    def test_basic_hold(self):
        sig = create_hold_signal(reason="no clear signal")
        assert sig.signal_type == SignalType.HOLD
        assert sig.reason == "no clear signal"
        assert sig.confidence == 0.0

    def test_hold_empty_reason(self):
        sig = create_hold_signal()
        assert sig.signal_type == SignalType.HOLD
        assert sig.reason == ""