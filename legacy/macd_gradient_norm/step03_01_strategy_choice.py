"""
step03_01: 다중 전략 구성 선택 파일

이 파일에서는 어떤 조합 전략을 사용할지 선택해서 노출한다.
실제 조합 구현은 `j2_strategies.composition` 공통 계층에서 관리한다.
"""

import sys
from pathlib import Path

# 프로젝트 루트 경로 추가
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))

from j2_strategies.composition import FusedStrategy as BaseFusedStrategy
from j2_strategies.composition import StrategyPipeline as _StrategyPipeline
from j2_strategies.composition import resolve_active_option, build_active_strategy_class
from j2_strategies.decision.validated.technical_indicators.macd_oscillator import MACDOscillatorStrategy
from j2_strategies.decision.experimental.gradient_change import GradientChangeStrategy
from j1_data_pipeline.phase02_preprocessor.Normalization import NormalizeByLastClose

StrategyPipeline = _StrategyPipeline

STRATEGY_OPTIONS = {
    # 현재 기본 조합: MACD + Gradient(정규화 적용)
    "macd_gradient_norm": {
        "kind": "fused",
        "strategy_1_cls": MACDOscillatorStrategy,
        "strategy_2_cls": GradientChangeStrategy,
        "strategy_1_preprocessor_cls": None,
        "strategy_2_preprocessor_cls": NormalizeByLastClose,
    },
}

DEFAULT_OPTION = "macd_gradient_norm"
ACTIVE_OPTION = DEFAULT_OPTION


def _get_active_option() -> dict:
    return resolve_active_option(ACTIVE_OPTION, STRATEGY_OPTIONS)


def get_active_strategy_class():
    return build_active_strategy_class(
        ACTIVE_OPTION,
        STRATEGY_OPTIONS,
        fused_base_cls=BaseFusedStrategy,
    )


def create_fused_strategy(**params):
    """ACTIVE_OPTION 기준으로 BaseFusedStrategy 인스턴스를 생성한다."""
    strategy_class = get_active_strategy_class()
    return strategy_class(**params)


FusedStrategy = get_active_strategy_class()

__all__ = [
    "FusedStrategy",
    "StrategyPipeline",
    "STRATEGY_OPTIONS",
    "DEFAULT_OPTION",
    "ACTIVE_OPTION",
    "get_active_strategy_class",
    "create_fused_strategy",
]





if __name__ == "__main__":
    ## 테스트.
    import pandas as pd
    import numpy as np

    print("="*80)
    print("전략 테스트 - 더미 데이터")
    print("="*80 + "\n")

    # 더미 데이터 생성 (100개의 시계열 데이터)
    np.random.seed(42)

    dates = pd.date_range('2024-01-01', periods=100, freq='1h')
    base_price = 100

    # 랜덤 워크로 가격 생성
    price_changes = np.random.randn(100) * 2
    prices = base_price + np.cumsum(price_changes)

    # OHLCV 데이터 생성
    dummy_data = pd.DataFrame({
        'Open': prices * 0.998,
        'High': prices * 1.005,
        'Low': prices * 0.995,
        'Close': prices,
        'Volume': np.random.randint(1000, 10000, size=100)
    }, index=dates)

    print("📊 더미 데이터 샘플:")
    print(dummy_data.head())
    print(f"\n데이터 크기: {len(dummy_data)}개\n")

    print("🎯 전략 실행 중...\n")

    try:
        # ==================== 사용 예시: 하나의 flat dict로 전달 ====================
        params = {
            # 전략 1 (MACD Oscillator)
            'ema_short': 12,
            'ema_long': 26,
            'signal_period': 9,
            'lookback': 10,
            'attenuation': 2.0,
            
            # 전략 2 (Gradient Change)
            'interval': 20,
            'recent_check_interval': 5,
            'weight': 0.01,
            'target_price_ratio': 0.02,
            
            # 융합 설정
            'mode': 'WEIGHTED',
            'weights': [0.6, 0.4],
            'confidence_threshold': 0.3,
            
            # 포지션 사이징
            'ps_min_ratio': 0.01,
            'ps_max_ratio': 0.1,
            'ps_confidence_threshold': 0.3,
        }
        
        fused = FusedStrategy(**params)

        print(f"📊 설정된 융합 모드: {fused.mode}")
        print(f"⚖️  전략 가중치: {fused.weights}")
        print(f"🎯 신뢰도 임계값: {fused.confidence_threshold}\n")

        # do_process는 data_df만 받아서 실행
        signal_obj = fused.do_process(data_df=dummy_data)

        print(f"신호 타입: {signal_obj.signal_type.value}")
        print(f"신뢰도: {signal_obj.confidence:.3f}")
        print(f"이유: {signal_obj.reason}")
        print(f"매수 신호: {'✅ 매수' if signal_obj.is_buy() else '❌ 홀드'}")

        if signal_obj.is_buy():
            current_price = dummy_data['Close'].iloc[-1]
            available_cash = 1_000_000
            print(f"\n현재 가격: {current_price:.2f}")
            
            # 포지션 크기 결정 (전략 객체 내장)
            position = fused.calculate_position(signal_obj, available_cash, current_price)
            print(f"💰 투자 금액: {position.amount:,.0f}원 ({position.ratio*100:.1f}%)")
            print(f"📦 수량: {position.quantity:.4f}")
        else:
            print("현재 시점에서는 매수 조건을 충족하지 않습니다.")

        print("\n" + "="*80)
        print("✅ 테스트 완료!")
        print("="*80)

    except Exception as e:
        print(f"❌ 에러 발생: {e}")
        import traceback
        traceback.print_exc()
