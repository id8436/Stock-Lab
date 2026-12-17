"""Tuning 결과 종합 리포트(Excel + 비교) 빌더.

examples(step08_run_tuning.py)에서 직접 작성하던
- "한눈에 비교" rows 생성
- 통합 Excel(비교요약 + params_* + trials_*) 작성
로직을 phase01 공용 헬퍼로 옮겨놓는다.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from .excel_utils import make_unique_excel_sheet_title, safe_name
from .runners.backtest_executor import execute_backtest_once


def build_scope_comparison_rows(
    *,
    scope_results: List[Dict[str, Any]],
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    fused_strategy_class: type,
    backtest_config: Any,
) -> List[Dict[str, Any]]:
    """각 scope의 best_params를 "전체 계좌" 동일 조건으로 재평가하여 비교 rows 생성."""
    account_names = list(backtest_config.accounts.keys())
    rows = []
    for scope in scope_results:
        eval_result = execute_backtest_once(
            params=scope["best_params"],
            backtest_data=backtest_data,
            test_brokers=test_brokers,
            fused_strategy_class=fused_strategy_class,
            backtest_config=backtest_config,
        )

        row = {
            "scope": scope["scope"],
            "source_study_name": scope["study_name"],
            "best_value_in_scope": scope["best_value"],
            "overall_return": eval_result.get("total_return", 0),
            "overall_win_rate": eval_result.get("win_rate", 0),
            "overall_fees": eval_result.get("total_fees", 0),
            "best_params": scope["best_params"],
        }
        for acc_name in account_names:
            info = eval_result.get("per_account", {}).get(acc_name, {})
            row[f"return__{acc_name}"] = info.get("return", None)
            row[f"win_rate__{acc_name}"] = info.get("win_rate", None)
        rows.append(row)
    return rows


def write_combined_tuning_excel(
    *,
    xlsx_path: Path,
    scope_results: List[Dict[str, Any]],
    comparison_rows: List[Dict[str, Any]],
) -> None:
    """통합 Excel 저장.

    탭 구성:
        - comparison_full     : 비교 전체 원본 (계좌별 컬럼 포함)
        - 비교요약            : 종합 지표만
        - params_<scope>      : scope별 best params + 메타
        - trials_<scope>      : scope별 trials_df (있는 것만)
    """
    comparison_df = pd.DataFrame(comparison_rows)

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        used: set = set()

        full_sheet = make_unique_excel_sheet_title("comparison_full", used)
        comparison_df.to_excel(writer, sheet_name=full_sheet, index=False)

        summary_cols = [
            c for c in comparison_df.columns
            if c != "best_params"
            and not c.startswith("return__")
            and not c.startswith("win_rate__")
        ]
        summary_sheet = make_unique_excel_sheet_title("비교요약", used)
        comparison_df[summary_cols].to_excel(writer, sheet_name=summary_sheet, index=False)

        # scope별 best params
        for scope in scope_results:
            params = scope["best_params"]
            sheet_name = make_unique_excel_sheet_title(f"params_{scope['scope']}", used)
            meta = [
                {"파라미터": "scope",         "값": scope["scope"]},
                {"파라미터": "best_score(%)", "값": round(scope["best_value"], 4)},
                {"파라미터": "n_trials",      "값": scope["n_trials"]},
                {"파라미터": "---",           "값": ""},
            ]
            rows = [{"파라미터": k, "값": v} for k, v in params.items()]
            pd.DataFrame(meta + rows).to_excel(writer, sheet_name=sheet_name, index=False)

        # scope별 trials
        for scope in scope_results:
            trials_df = scope.get("trials_df")
            if trials_df is None:
                continue
            sheet_name = make_unique_excel_sheet_title(f"trials_{scope['scope']}", used)
            if trials_df.empty:
                pd.DataFrame([{"message": "no trial rows"}]).to_excel(writer, sheet_name=sheet_name, index=False)
            else:
                trials_df.to_excel(writer, sheet_name=sheet_name, index=False)


def write_independent_tuning_excel(
    *,
    xlsx_path: Path,
    scope_results: List[Dict[str, Any]],
    score_label: str = "Objective score",
) -> None:
    """Write one params/trials sheet pair per independent tuning scope.

    No cross-scope performance summary is created because account currencies and
    markets are tuned independently and their objective values are not comparable.
    """
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        used: set = set()
        for scope in scope_results:
            scope_name = safe_name(scope.get("study_name", scope.get("scope", "scope")))
            params_sheet = make_unique_excel_sheet_title(f"params_{scope_name}", used)
            trials_sheet = make_unique_excel_sheet_title(f"trials_{scope_name}", used)
            param_rows = [
                {"item": "scope", "value": scope.get("scope")},
                {"item": f"best_{score_label}_pct", "value": scope.get("best_value")},
                {"item": "completed_trials", "value": scope.get("n_trials")},
            ]
            for key, label in (
                ("training_score_pct_of_initial", "training_score_pct_of_initial"),
                ("validation_score_pct_of_initial", "validation_score_pct_of_initial"),
                ("validation_status", "validation_status"),
                ("training_window", "training_window"),
                ("validation_window", "validation_window"),
            ):
                if key in scope:
                    value = scope[key]
                    if isinstance(value, (dict, list, tuple)):
                        value = json.dumps(value, ensure_ascii=False, default=str)
                    param_rows.append({"item": label, "value": value})
            for name, value in scope.get("best_params", {}).items():
                if name == "target_weights" and isinstance(value, dict):
                    param_rows.extend(
                        {"item": f"target_weight__{ticker}", "value": weight}
                        for ticker, weight in value.items()
                    )
                else:
                    param_rows.append({"item": name, "value": value})
            pd.DataFrame(param_rows).to_excel(writer, sheet_name=params_sheet, index=False)

            trials_df = scope.get("trials_df")
            if trials_df is None or trials_df.empty:
                pd.DataFrame([{"message": "no trial rows"}]).to_excel(
                    writer, sheet_name=trials_sheet, index=False
                )
            else:
                display_trials = trials_df.rename(
                    columns={"value": f"{score_label} (%)", "score": f"{score_label} (%)"}
                )
                display_trials.to_excel(writer, sheet_name=trials_sheet, index=False)


