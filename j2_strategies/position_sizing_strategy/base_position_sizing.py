"""
포지션 크기 결정 전략 (Position Sizing Strategy)

설계 철학:
- 신호 전략이 "언제 사야 하는가?"를 결정한다면
- 포지션 크기 전략은 "얼마나 사야 하는가?"를 결정합니다

주요 고려 요소:
1. 신호 신뢰도 (confidence): 확신이 높을수록 큰 포지션
2. 현재 자본 상태: 가용 자금, 기존 포지션 비율
3. 리스크 관리: 한 번에 너무 많이 투자하지 않기
4. 변동성: 변동성이 크면 포지션 축소
5. 시장 상황: 상승장/하락장에 따른 조절
"""
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Dict, Any
from abc import ABC, abstractmethod


class PositionSizingType(Enum):
    """포지션 크기 결정 방식"""
    FIXED_AMOUNT = "fixed_amount"  # 고정 금액 (예: 항상 10만원)
    FIXED_RATIO = "fixed_ratio"  # 고정 비율 (예: 항상 자본의 10%)
    CONFIDENCE_BASED = "confidence_based"  # 신뢰도 기반 (confidence에 비례)
    KELLY_CRITERION = "kelly_criterion"  # 켈리 공식 (수학적 최적화)
    VOLATILITY_ADJUSTED = "volatility_adjusted"  # 변동성 조정 (ATR 기반)
    RISK_PARITY = "risk_parity"  # 리스크 균등 배분


@dataclass
class PositionSize:
    """포지션 크기 정보"""
    amount: float  # 투자 금액 (원화)
    ratio: float  # 투자 비율 (0.0~1.0)
    quantity: Optional[float] = None  # 매수 수량 (계산된 값)
    sizing_type: Optional[PositionSizingType] = None  # 사용된 방식
    reason: str = ""  # 결정 이유
    metadata: Optional[Dict[str, Any]] = None  # 추가 정보

    def __post_init__(self):
        """유효성 검사"""
        if self.amount < 0:
            raise ValueError(f"투자 금액은 음수일 수 없습니다: {self.amount}")
        if not 0.0 <= self.ratio <= 1.0:
            raise ValueError(f"투자 비율은 0~1 사이여야 합니다: {self.ratio}")


class PositionSizer(ABC):
    """포지션 크기 결정 전략 베이스 클래스"""

    def __init__(self, **params):
        """
        Args:
            **params: 전략별 파라미터
        """
        self.params = params

    @abstractmethod
    def calculate(self,
                  signal_confidence: float,
                  available_cash: float,
                  current_price: float,
                  portfolio_value: float = None,
                  **kwargs) -> PositionSize:
        """
        포지션 크기 계산

        Args:
            signal_confidence: 신호 신뢰도 (0.0~1.0)
            available_cash: 가용 현금
            current_price: 현재 가격
            portfolio_value: 전체 포트폴리오 가치 (옵션)
            **kwargs: 추가 정보 (volatility, win_rate, 등)

        Returns:
            PositionSize: 계산된 포지션 크기
        """
        pass


# ==================== 팩토리 함수 ====================
# 구체적인 전략 클래스들은 각각의 파일로 분리되었습니다.
# - fixed_amount.py: FixedAmountSizer
# - fixed_ratio.py: FixedRatioSizer
# - confidence_based.py: ConfidenceBasedSizer (추천)
# - kelly_criterion.py: KellyCriterionSizer
# - volatility_adjusted.py: VolatilityAdjustedSizer (추천)
# - risk_parity.py: RiskParitySizer


def get_position_sizer(sizing_type: PositionSizingType, **params) -> PositionSizer:
    """
    포지션 크기 전략 팩토리 함수

    Args:
        sizing_type: 사용할 전략 타입
        **params: 전략별 파라미터

    Returns:
        PositionSizer 인스턴스

    Example:
        # 신뢰도 기반 전략 사용
        sizer = get_position_sizer(
            PositionSizingType.CONFIDENCE_BASED,
            min_ratio=0.1,
            max_ratio=0.3
        )

        position = sizer.calculate(
            signal_confidence=0.8,
            available_cash=1000000,
            current_price=50000
        )
    """
    # 각 전략 클래스를 필요할 때만 import (lazy loading)
    if sizing_type == PositionSizingType.FIXED_AMOUNT:
        from .fixed_amount import FixedAmountSizer
        return FixedAmountSizer(**params)

    elif sizing_type == PositionSizingType.FIXED_RATIO:
        from .fixed_ratio import FixedRatioSizer
        return FixedRatioSizer(**params)

    elif sizing_type == PositionSizingType.CONFIDENCE_BASED:
        from .confidence_based import ConfidenceBasedSizer
        return ConfidenceBasedSizer(**params)

    elif sizing_type == PositionSizingType.KELLY_CRITERION:
        from .kelly_criterion import KellyCriterionSizer
        return KellyCriterionSizer(**params)

    elif sizing_type == PositionSizingType.VOLATILITY_ADJUSTED:
        from .volatility_adjusted import VolatilityAdjustedSizer
        return VolatilityAdjustedSizer(**params)

    elif sizing_type == PositionSizingType.RISK_PARITY:
        from .risk_parity import RiskParitySizer
        return RiskParitySizer(**params)

    else:
        raise ValueError(f"지원하지 않는 포지션 크기 전략: {sizing_type}")



# ==================== 테스트 코드 ====================

if __name__ == "__main__":
    print("="*80)
    print("포지션 크기 전략 테스트")
    print("="*80 + "\n")

    # 공통 입력
    available_cash = 1_000_000  # 100만원
    current_price = 50_000  # 5만원

    test_cases = [
        ("신뢰도: 낮음", 0.3),
        ("신뢰도: 중간", 0.6),
        ("신뢰도: 높음", 0.9),
    ]

    strategies = [
        ("고정 금액", PositionSizingType.FIXED_AMOUNT, {'fixed_amount': 200000}),
        ("고정 비율", PositionSizingType.FIXED_RATIO, {'fixed_ratio': 0.2}),
        ("신뢰도 기반", PositionSizingType.CONFIDENCE_BASED, {'min_ratio': 0.05, 'max_ratio': 0.3}),
        ("변동성 조정", PositionSizingType.VOLATILITY_ADJUSTED, {'base_ratio': 0.2}),
    ]

    for strategy_name, sizing_type, params in strategies:
        print(f"\n📊 {strategy_name} 전략")
        print("-" * 80)

        sizer = get_position_sizer(sizing_type, **params)

        for case_name, confidence in test_cases:
            position = sizer.calculate(
                signal_confidence=confidence,
                available_cash=available_cash,
                current_price=current_price,
                volatility=1000  # 변동성 조정 전략용
            )

            print(f"{case_name:15} | "
                  f"투자금: {position.amount:10,.0f}원 ({position.ratio * 100:5.1f}%) | "
                  f"수량: {position.quantity:8.4f} | "
                  f"{position.reason}")

    print("\n" + "="*80)
    print("✅ 테스트 완료")
    print("="*80)
