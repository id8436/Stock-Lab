"""Per-scope tuning runner.

scope = "global" | "account:<name>" 등 하나의 단위 튜닝을 실행하고
표준 결��� dict를 반환한다.

이 모듈은 examples(step08_run_tuning.py)의 핵심 _run_tuning_once 로직을
재사용 가능한 phase01 헬퍼로 옮겨놓은 것이다.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from .runners.search_runners import run_optuna, run_random, run_grid


def run_tuning_once(
    *,
    scope_label: str,
    scoped_study_name: str,
    scoped_backtest_config: Any,
    n_trials: int,
    random_seed: int,
    tuning_method: str,
    results_dir: Path,
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    save_optuna_db: bool,
    tuning_config: Any,
    fused_strategy_class: type,
) -> Dict[str, Any]:
    """단일 스코프(global / account 등)에 대해 1회 튜닝 실행.

    Returns:
        {scope, study_name, n_trials, best_value, best_params, study, trials_df, study_db_path}
    """
    print(f"-- 튜닝 스코프: {scope_label}")

    study_db_path: Optional[Path] = None
    trials_df: Optional[pd.DataFrame] = None
    study_obj = None

    if tuning_method == "optuna":
        tuning_result = run_optuna(
            n_trials,
            scoped_study_name,
            results_dir,
            backtest_data,
            test_brokers,
            tuning_config,
            fused_strategy_class,
            scoped_backtest_config,
            save_optuna_db,
        )
        best_params = tuning_result["best_params"]
        best_value = tuning_result["best_value"]
        trials_df = tuning_result["trials_df"]
        study_db_path = tuning_result["study_db_path"]
        study_obj = tuning_result["study"]

    elif tuning_method == "random":
        tuning_result = run_random(
            n_trials, random_seed,
            backtest_data, test_brokers,
            tuning_config, fused_strategy_class,
            scoped_backtest_config,
        )
        best_params = tuning_result["best_params"]
        best_value = tuning_result["best_value"]
        trials_df = pd.DataFrame(tuning_result["tunning_results"])
        if not trials_df.empty and "score" in trials_df.columns:
            trials_df = trials_df.sort_values("score", ascending=False, kind="stable")

    elif tuning_method == "grid":
        tuning_result = run_grid(
            backtest_data, test_brokers,
            tuning_config, fused_strategy_class,
            scoped_backtest_config,
        )
        best_params = tuning_result["best_params"]
        best_value = tuning_result["best_value"]
        trials_df = pd.DataFrame(tuning_result["tunning_results"])
        if not trials_df.empty and "score" in trials_df.columns:
            trials_df = trials_df.sort_values("score", ascending=False, kind="stable")

    else:
        raise ValueError(f"지원하지 않는 TUNING_METHOD: {tuning_method}")

    score_label = getattr(tuning_config, "SCORE_LABEL", "최고 점수")
    print(f"OK [{scope_label}] {score_label}: {best_value:.2f}%")

    return {
        "scope": scope_label,
        "study_name": scoped_study_name,
        "n_trials": n_trials,
        "best_value": best_value,
        "best_params": best_params,
        "study": study_obj,
        "trials_df": trials_df,
        "study_db_path": str(study_db_path.resolve()) if study_db_path else "",
    }
