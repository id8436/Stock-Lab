"""백테스트 실행 및 평가 로직."""

from __future__ import annotations

from typing import Any, Callable, Dict, Tuple

from j3_infrastructure.back_test_method import resolve_backtest_method


def execute_backtest_once(
    params: Dict[str, Any],
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    fused_strategy_class: type,
    backtest_config: Any,
    backtest_method: Callable = None,
    tuning_config: Any = None,
) -> Dict[str, Any]:
    """파라미터 1개에 대한 백테스트 1회 실행.

    Args:
        params: 테스트할 파라미터 dict
        backtest_data: 백테스트 데이터
        test_brokers: 테스트 브로커들
        fused_strategy_class: 전략 클래스
        backtest_config: 백테스트 설정
        backtest_method: 선택 가능한 백테스트 메서드 (기본값: sequential)
        tuning_config: 튜닝 설정 (TUNING_BACKTEST_METHOD 사용 시)
    """
    from ..utils import extract_risk_params

    custom_runner: Callable[..., Dict[str, Any]] | None = (
        getattr(tuning_config, "execute_backtest", None) if tuning_config else None
    )
    if callable(custom_runner):
        return custom_runner(
            params=params,
            backtest_data=backtest_data,
            test_brokers=test_brokers,
            backtest_config=backtest_config,
            verbose=False,
        )

    # 백테스트 메서드 결정 (공통 디스패처 사용)
    method_name = getattr(tuning_config, 'TUNING_BACKTEST_METHOD', 'sequential') if tuning_config else None
    resolved_method = resolve_backtest_method(method=method_name, explicit_method=backtest_method)

    take_profit, stop_loss = extract_risk_params(params)
    return resolved_method(
        all_data=backtest_data,
        strategy_params=params,
        strategy_factory=fused_strategy_class,
        accounts=backtest_config.accounts,
        test_brokers=test_brokers,
        verbose=False,
        take_profit=take_profit,
        stop_loss=stop_loss,
    )


def evaluate_params(
    params: Dict[str, Any],
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    tuning_config: Any,
    fused_strategy_class: type,
    backtest_config: Any,
    backtest_method: Callable = None,
) -> Tuple[Dict[str, Any], float]:
    """백테스트 실행 후 (결과 dict, 점수) 반환."""
    backtest_result = execute_backtest_once(
        params, backtest_data, test_brokers, fused_strategy_class, backtest_config, backtest_method, tuning_config
    )
    result_objective = getattr(tuning_config, "calculate_objective_from_result", None)
    if callable(result_objective):
        score = result_objective(backtest_result)
    else:
        score = tuning_config.calculate_objective(
            backtest_result["total_final"], backtest_result["total_init"]
        )
    return backtest_result, score


def print_trial_result(
    trial_label: str,
    score: float,
    backtest_result: Dict[str, Any],
    score_label: str = "수익률",
) -> None:
    """시행 결과 출력."""
    per_account = backtest_result.get("per_account", {})
    if len(per_account) == 1:
        account_result = next(iter(per_account.values()))
        final_value = float(account_result.get("final", backtest_result["total_final"]))
        currency = account_result.get("payment_currency", "")
        final_label = f"최종 평가액 {final_value:,.2f} {currency}".strip()
    else:
        final_label = f"최종 현금 잔액 합계 {backtest_result['total_final']:,.2f}"
    print(
        f"{trial_label}: {score_label} {score:6.2f}% | "
        f"{final_label} | 수수료 {backtest_result['total_fees']:,.2f}"
    )
