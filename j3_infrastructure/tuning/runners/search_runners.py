"""최적화 알고리즘 (Optuna/Random/Grid) 실행."""

from __future__ import annotations

import itertools
import random
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Optional, Tuple



def run_optuna(
    n_trials: int,
    study_name: str,
    results_dir: Path,
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    tuning_config: Any,
    fused_strategy_class: type,
    backtest_config: Any,
    save_optuna_db: bool = True,
    backtest_method: Callable = None,
) -> Dict[str, Any]:
    """Optuna 베이지안 최적화 실행."""
    import optuna
    from .backtest_executor import evaluate_params, print_trial_result

    study_db_path: Optional[Path] = results_dir / f"{study_name}.db" if save_optuna_db else None
    storage = f"sqlite:///{study_db_path}" if study_db_path else None
    study = optuna.create_study(
        study_name=study_name,
        direction="maximize",
        storage=storage,
        load_if_exists=True,
    )

    def objective(trial):
        params = tuning_config.get_optuna_params(trial)
        if not tuning_config.check_constraints(params):
            raise optuna.exceptions.TrialPruned()
        try:
            backtest_result, score = evaluate_params(params, backtest_data, test_brokers, tuning_config, fused_strategy_class, backtest_config, backtest_method)
            trial.set_user_attr("total_fees", float(backtest_result.get("total_fees", 0.0)))
            trial.set_user_attr("total_final", float(backtest_result.get("total_final", 0.0)))
            per_account = backtest_result.get("per_account", {})
            if len(per_account) == 1:
                account_result = next(iter(per_account.values()))
                for metric in ("return", "win_rate", "total_fees", "trades", "final_value_with_unrealized"):
                    value = account_result.get(metric)
                    if value is not None:
                        trial.set_user_attr(f"account_{metric}", float(value))
            print_trial_result(
                f"Trial {trial.number:3d}",
                score,
                backtest_result,
                score_label=getattr(tuning_config, "SCORE_LABEL", "수익률"),
            )
            return score
        except Exception as e:
            print(f"Trial {trial.number} 실패: {e}")
            raise optuna.exceptions.TrialPruned()

    study.optimize(objective, n_trials=n_trials, show_progress_bar=True)
    complete_trials = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    if not complete_trials:
        raise RuntimeError("완료된 trial이 없습니다. 탐색 조건 또는 데이터 구간을 확인하세요.")

    best_params = study.best_params
    return {
        "best_params": best_params,
        "best_value": study.best_value,
        "trials_df": study.trials_dataframe(),
        "study": study,
        "study_db_path": study_db_path,
    }


def run_search_with_param_iter(
    param_iter: Iterable[Tuple[int, Dict[str, Any]]],
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    tuning_config: Any,
    fused_strategy_class: type,
    backtest_config: Any,
    backtest_method: Callable = None,
) -> Dict[str, Any]:
    """Random/Grid 공통 루프."""
    from ..utils import build_result_row, extract_best_params
    from .backtest_executor import evaluate_params, print_trial_result
    initial_krw = sum(acc["budget"] for acc in backtest_config.accounts.values())
    rows = []

    for trial_idx, params in param_iter:
        if not tuning_config.check_constraints(params):
            continue
        try:
            backtest_result, score = evaluate_params(params, backtest_data, test_brokers, tuning_config, fused_strategy_class, backtest_config, backtest_method)
            rows.append(build_result_row(params, backtest_result["total_final"], initial_krw, score))
            print_trial_result(
                f"Trial {trial_idx:3d}",
                score,
                backtest_result,
                score_label=getattr(tuning_config, "SCORE_LABEL", "수익률"),
            )
        except Exception as e:
            print(f"Trial {trial_idx} 실패: {e}")

    if not rows:
        raise RuntimeError("유효한 탐색 결과가 없습니다.")

    best_row = max(rows, key=lambda x: x["score"])
    return {
        "best_params": extract_best_params(best_row),
        "best_value": best_row["score"],
        "tunning_results": rows,
    }


def run_random(
    n_trials: int,
    random_seed: int,
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    tuning_config: Any,
    fused_strategy_class: type,
    backtest_config: Any,
    backtest_method: Callable = None,
) -> Dict[str, Any]:
    """Random search 실행."""
    from ..utils import sample_random_params_from_specs
    specs = tuning_config.get_random_search_space()
    rng = random.Random(random_seed)
    param_iter = ((idx, sample_random_params_from_specs(specs, rng)) for idx in range(n_trials))
    try:
        return run_search_with_param_iter(param_iter, backtest_data, test_brokers, tuning_config, fused_strategy_class, backtest_config, backtest_method)
    except RuntimeError as e:
        if str(e) == "유효한 탐색 결과가 없습니다.":
            raise RuntimeError("유효한 random search 결과가 없습니다.")
        raise


def run_grid(
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    tuning_config: Any,
    fused_strategy_class: type,
    backtest_config: Any,
    backtest_method: Callable = None,
) -> Dict[str, Any]:
    """Grid search 실행."""
    space = tuning_config.get_grid_search_space()
    keys = list(space.keys())
    combos = itertools.product(*(space[k] for k in keys))
    param_iter = ((idx, dict(zip(keys, combo))) for idx, combo in enumerate(combos))
    try:
        return run_search_with_param_iter(param_iter, backtest_data, test_brokers, tuning_config, fused_strategy_class, backtest_config, backtest_method)
    except RuntimeError as e:
        if str(e) == "유효한 탐색 결과가 없습니다.":
            raise RuntimeError("유효한 grid search 결과가 없습니다.")
        raise

