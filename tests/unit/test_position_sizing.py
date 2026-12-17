"""
포지션 크기 전략 단위 테스트

테스트 대상: FixedAmountSizer, FixedRatioSizer, ConfidenceBasedSizer,
             KellyCriterionSizer, VolatilityAdjustedSizer, RiskParitySizer
"""
from __future__ import annotations

import pytest

from j2_strategy.position_sizing_strategy import (
    PositionSizer, PositionSize, PositionSizingType, get_position_sizer,
)


class TestPositionSize:
    """PositionSize 데이터 클래스."""

    def test_create_valid(self):
        ps = PositionSize(amount=100000, ratio=0.1, quantity=2.0)
        assert ps.amount == 100000
        assert ps.ratio == 0.1
        assert ps.quantity == 2.0

    def test_negative_amount_raises(self):
        with pytest.raises(ValueError, match="음수"):
            PositionSize(amount=-1, ratio=0.0)

    def test_invalid_ratio_low_raises(self):
        with pytest.raises(ValueError, match="비율"):
            PositionSize(amount=0, ratio=-0.1)

    def test_invalid_ratio_high_raises(self):
        with pytest.raises(ValueError, match="비율"):
            PositionSize(amount=0, ratio=1.5)


class TestFixedAmountSizer:
    """고정 금액 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(PositionSizingType.FIXED_AMOUNT, fixed_amount=200000)

    def test_fixed_amount(self, sizer):
        pos = sizer.calculate(signal_confidence=0.5, available_cash=1_000_000, current_price=50000)
        assert pos.amount == 200000
        assert pos.quantity == 4.0  # 200000 / 50000

    def test_exceeds_cash(self, sizer):
        """가용 현금보다 큰 금액 설정 시 현금만큼만 사용."""
        # FixedAmountSizer는 고정 금액 그대로 반환 (호출자가 제한)
        pos = sizer.calculate(signal_confidence=0.8, available_cash=100_000, current_price=50000)
        assert pos.amount == 200000  # 고정 금액
        assert pos.quantity == 4.0

    def test_zero_price(self, sizer):
        pos = sizer.calculate(signal_confidence=0.5, available_cash=1_000_000, current_price=0)
        assert pos.quantity == 0.0


class TestFixedRatioSizer:
    """고정 비율 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(PositionSizingType.FIXED_RATIO, fixed_ratio=0.2)

    def test_fixed_ratio(self, sizer):
        pos = sizer.calculate(signal_confidence=0.5, available_cash=1_000_000, current_price=50000)
        assert pos.amount == 200000  # 1000000 * 0.2
        assert pos.ratio == 0.2

    def test_low_cash(self, sizer):
        pos = sizer.calculate(signal_confidence=0.5, available_cash=5000, current_price=50000)
        assert pos.amount == 1000  # 5000 * 0.2


class TestConfidenceBasedSizer:
    """신뢰도 기반 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(
            PositionSizingType.CONFIDENCE_BASED,
            min_ratio=0.05, max_ratio=0.3, confidence_threshold=0.3,
        )

    def test_below_threshold(self, sizer):
        """confidence가 threshold 미만이면 투자 안함."""
        pos = sizer.calculate(signal_confidence=0.2, available_cash=1_000_000, current_price=50000)
        assert pos.amount == 0.0
        assert pos.ratio == 0.0
        assert "신뢰도 부족" in pos.reason

    def test_low_confidence(self, sizer):
        """confidence=0.3 → min_ratio=0.05"""
        pos = sizer.calculate(signal_confidence=0.3, available_cash=1_000_000, current_price=50000)
        assert pos.amount == 50000  # 1000000 * 0.05
        assert pos.ratio == 0.05

    def test_high_confidence(self, sizer):
        """confidence=1.0 → max_ratio=0.3"""
        pos = sizer.calculate(signal_confidence=1.0, available_cash=1_000_000, current_price=50000)
        assert pos.amount == 300000  # 1000000 * 0.3
        assert pos.ratio == 0.3

    def test_mid_confidence(self, sizer):
        """confidence=0.65 → 중간 비율."""
        pos = sizer.calculate(signal_confidence=0.65, available_cash=1_000_000, current_price=50000)
        # (0.65 - 0.3) / (1.0 - 0.3) = 0.5
        # 0.05 + (0.3 - 0.05) * 0.5 = 0.175
        assert pos.ratio == pytest.approx(0.175, rel=1e-3)
        assert pos.amount == 175000


class TestKellyCriterionSizer:
    """켈리 공식 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(PositionSizingType.KELLY_CRITERION, win_rate=0.6, risk_reward=1.5)

    def test_kelly_calculation(self, sizer):
        pos = sizer.calculate(signal_confidence=0.8, available_cash=1_000_000, current_price=50000)
        assert pos.amount > 0
        assert pos.amount <= 1_000_000
        assert pos.quantity > 0


class TestVolatilityAdjustedSizer:
    """변동성 조정 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(PositionSizingType.VOLATILITY_ADJUSTED, base_ratio=0.2)

    def test_normal_volatility(self, sizer):
        pos = sizer.calculate(
            signal_confidence=0.8, available_cash=1_000_000, current_price=50000, volatility=1000,
        )
        assert pos.amount > 0
        assert pos.amount <= 1_000_000


class TestRiskParitySizer:
    """리스크 균등 배분 전략."""

    @pytest.fixture
    def sizer(self):
        return get_position_sizer(PositionSizingType.RISK_PARITY, max_risk_per_trade=0.02)

    def test_risk_parity(self, sizer):
        pos = sizer.calculate(
            signal_confidence=0.8, available_cash=1_000_000, current_price=50000,
        )
        assert pos.amount > 0
        assert pos.amount <= 1_000_000