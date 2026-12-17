import pandas as pd
import optuna

from j3_infrastructure.tuning.optimizers.optuna_optimizer import (
    build_optuna_report_body,
)
from j3_infrastructure.tuning import (
    build_tuning_run_overview_html,
    write_independent_tuning_excel,
    write_parameter_impact_report,
)


def make_optuna_study():
    study = optuna.create_study(direction="maximize")

    def objective(trial):
        ratio = trial.suggest_float("ratio", 0.8, 1.0)
        mode = trial.suggest_categorical("mode", ["time", "threshold"])
        return ratio + (0.1 if mode == "time" else 0.0)

    study.optimize(objective, n_trials=8)
    return study


def test_optuna_report_contains_interactive_diagnostic_graph_sections():
    report = build_optuna_report_body(
        make_optuna_study(), "study", 8, score_label="최종 평가액 / 초기자산"
    )

    for label in (
        "Optimization History",
        "Empirical Distribution Function (EDF)",
        "Parameter Importance",
        "Contour",
        "Parallel Coordinate",
        "Slice Plot",
        "Parameter Rank",
        "Trial Timeline",
    ):
        assert label in report
    assert "Best Value (최종 평가액 / 초기자산, %)" in report


def test_tuning_overview_does_not_rank_scope_performance():
    html = build_tuning_run_overview_html(
        account_entries=[
            {
                "account": "KRW account",
                "method": "optuna",
                "n_trials": 30,
                "training_score_pct": 134.5,
                "validation_score_pct": 112.8,
                "validation_status": "completed_non_independent",
                "training_window": {
                    "start_time": "2026-04-01 00:00:00",
                    "end_time_exclusive": "2026-09-01 00:00:00",
                },
                "validation_window": {
                    "start_time": "2026-09-01 00:00:00",
                    "end_time_exclusive": "2026-10-01 00:00:00",
                },
                "best_backtest_report": "account/report.html",
                "validation_backtest_report": "account/validation.html",
            }
        ],
        created_at="2026-10-10 12:00:00",
        optuna_report_url="optuna.html",
        parameter_impact_url="parameter_impact.html",
        walk_forward_report_url="walk_forward/walk_forward_overview.html",
    )

    assert "KRW account" in html
    assert "Optuna 그래프 보고서" in html
    assert "파라미터별 점수 분포" in html
    assert "계좌 간 최고 수익률 순위는 만들지 않습니다" in html
    assert "134.50%" in html
    assert "112.80%" in html
    assert "완료 (비독립)" in html
    assert "[2026-04-01 00:00:00, 2026-09-01 00:00:00)" in html
    assert "[2026-09-01 00:00:00, 2026-10-01 00:00:00)" in html
    assert "튜닝 구간 보고서" in html
    assert "검증 구간 보고서" in html
    assert 'href="walk_forward/walk_forward_overview.html"' in html
    assert "워크 포워드 결과" in html
    assert "best_value" not in html
    assert "전체 수익률" not in html


def test_independent_excel_contains_only_scope_specific_params_and_trials(tmp_path):
    path = tmp_path / "tuning.xlsx"
    write_independent_tuning_excel(
        xlsx_path=path,
        scope_results=[
            {
                "scope": "account:KOSPI",
                "best_value": 1.25,
                "best_params": {"ratio": 0.95, "target_weights": {"005930": 0.7, "000660": 0.3}},
                "n_trials": 2,
                "training_score_pct_of_initial": 134.5,
                "validation_score_pct_of_initial": 112.8,
                "validation_status": "completed_non_independent",
                "trials_df": pd.DataFrame({"value": [0.5, 1.25], "params_ratio": [0.8, 0.95]}),
            },
            {
                "scope": "account:CRYPTO",
                "best_value": -0.5,
                "best_params": {"ratio": 0.8},
                "n_trials": 1,
                "trials_df": pd.DataFrame({"value": [-0.5], "params_ratio": [0.8]}),
            },
        ],
        score_label="최종 평가액 / 초기자산",
    )

    sheets = pd.ExcelFile(path).sheet_names
    assert len(sheets) == 4
    assert all(name.startswith(("params_", "trials_")) for name in sheets)
    assert not any("comparison" in name.lower() or "summary" in name.lower() for name in sheets)
    params = pd.read_excel(path, sheet_name=next(name for name in sheets if name.startswith("params_")))
    assert "target_weight__005930" in params["item"].tolist()
    assert "best_최종 평가액 / 초기자산_pct" in params["item"].tolist()
    assert params.loc[params["item"] == "training_score_pct_of_initial", "value"].iloc[0] == 134.5
    assert params.loc[params["item"] == "validation_score_pct_of_initial", "value"].iloc[0] == 112.8


def test_parameter_impact_html_has_score_distribution_graphs(tmp_path):
    frames = {
        "account:KRW": pd.DataFrame({
            "value": [1.0, 2.0, 3.0],
            "params_ratio": [0.8, 0.9, 1.0],
            "params_mode": ["time", "threshold", "time"],
        })
    }
    paths = write_parameter_impact_report(
        output_dir=tmp_path,
        trial_frames=frames,
        param_specs={
            "ratio": {"type": "float"},
            "mode": {"type": "categorical", "choices": ["time", "threshold"]},
        },
        score_label="최종 평가액 / 초기자산",
    )

    html = paths["html"].read_text(encoding="utf-8")
    assert "plotly-latest.min.js" in html
    assert "trial score distribution" in html
    assert "점수 기준: 최종 평가액 / 초기자산 (%)" in html
    assert paths["html"].exists()
