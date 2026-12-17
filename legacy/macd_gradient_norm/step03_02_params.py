"""step03_2: 전략 옵션별 파라미터 설정."""

from copy import deepcopy

from step03_01_strategy_choice import ACTIVE_OPTION


# 옵션별 기본 파라미터 프리셋
PARAMS_BY_OPTION = {
    "macd_gradient_norm": {
        # ===== 전략 1: MACD Oscillator =====
        'ema_short': 12,
        'ema_long': 26,
        'signal_period': 9,
        'lookback': 10,
        'attenuation': 2.0,

        # ===== 전략 2: Gradient Change =====
        'interval': 20,
        'recent_check_interval': 5,
        'weight': 0.01,
        'target_price_ratio': 0.02,

        # ===== 융합 설정 =====
        'mode': 'WEIGHTED',
        'weights': [0.6, 0.4],
        'confidence_threshold': 0.3,

        # ===== 포지션 사이징 =====
        'ps_min_ratio': 0.01,
        'ps_max_ratio': 0.1,
        'ps_confidence_threshold': 0.3,
    },
}


def get_params_for_option(option_name: str) -> dict:
    """전략 옵션에 맞는 파라미터 사본을 반환한다."""
    if option_name not in PARAMS_BY_OPTION:
        raise ValueError(
            f"step03_02_params.py에 옵션 '{option_name}' 파라미터가 없습니다. "
            f"등록된 옵션: {list(PARAMS_BY_OPTION.keys())}"
        )
    return deepcopy(PARAMS_BY_OPTION[option_name])


ACTIVE_STRATEGY_OPTION = ACTIVE_OPTION
params = get_params_for_option(ACTIVE_STRATEGY_OPTION)

# 하위 호환성
test_params = params




