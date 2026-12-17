"""백테스트 메서드 디스패처.

여러 백테스트 메서드(sequential, walk_forward, ...)를 단일 인터페이스로 호출.

사용 예:
    from j3_infrastructure.back_test_method import run_backtest_method

    result = run_backtest_method(
        method='sequential',
        all_data=all_data,
        strategy_params=params,
        strategy_factory=FusedStrategy,
        accounts=accounts,
        test_broker_factory=get_test_brokers,
    )

    # WFO
    result = run_backtest_method(
        method='walk_forward',
        all_data=all_data,
        strategy_params=params,
        strategy_factory=FusedStrategy,
        accounts=accounts,
        test_broker_factory=get_test_brokers,
        wfo_config=WFO_CONFIG,
        tuning_config=tuning_module,
        backtest_config=backtest_module,
    )
"""
from __future__ import annotations

from typing import Any, Callable, Dict


def resolve_backtest_method(
    method: str = 'sequential',
    explicit_method: Callable = None,
) -> Callable:
    """백테스트 메서드 이름 → 호출 가능한 함수.

    Args:
        method: 메서드 이름 ('sequential' | 'walk_forward')
        explicit_method: 직접 전달된 callable (우선)

    Returns:
        백테스트 함수
    """
    if explicit_method is not None:
        return explicit_method

    name = (method or 'sequential').lower()

    if name == 'sequential':
        from .sequential_backtest import run_backtest
        return run_backtest

    if name in ('walk_forward', 'wfo'):
        from .walk_forward_backtest import run_walk_forward_backtest
        return run_walk_forward_backtest

    if name in ('portfolio_rebalancing', 'rebalancing'):
        from .portfolio_rebalancing_backtest import run_portfolio_rebalancing_backtest
        return run_portfolio_rebalancing_backtest

    print(f"⚠️  미지원 백테스트 방식: {name}. 기본값(sequential)을 사용합니다.")
    from .sequential_backtest import run_backtest
    return run_backtest


def run_backtest_method(
    method: str = 'sequential',
    *,
    explicit_method: Callable = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """단일 진입점 디스패처. method에 맞는 백테스트 함수 호출.

    Args:
        method: 'sequential' | 'walk_forward'
        explicit_method: 직접 전달된 함수 (우선)
        **kwargs: 백테스트 함수에 전달할 인자

    Returns:
        백테스트 결과 dict (result_builder 표준 스키마)
    """
    fn = resolve_backtest_method(method=method, explicit_method=explicit_method)
    return fn(**kwargs)


