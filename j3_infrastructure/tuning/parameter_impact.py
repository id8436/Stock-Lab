"""Descriptive parameter-to-result analysis for tuning trials."""
from __future__ import annotations

from html import escape
from itertools import combinations
from math import floor
from pathlib import Path
from typing import Mapping

import pandas as pd

_SCORE_ALIASES = ("score_pct", "value", "score", "best_value")
_METRIC_ALIASES = {
    "fees": ("fees", "user_attrs_account_total_fees", "user_attrs_account_fees", "user_attrs_total_fees"),
    "trades": ("trades", "user_attrs_account_trades", "user_attrs_trade_count"),
    "win_rate": ("win_rate", "user_attrs_account_win_rate", "user_attrs_win_rate"),
    "return_pct": ("return_pct", "user_attrs_account_return"),
    "final_value": ("final_value", "user_attrs_account_final_value_with_unrealized", "user_attrs_total_final"),
}


def normalize_trial_frame(frame: pd.DataFrame, param_specs: Mapping[str, dict]) -> pd.DataFrame:
    """Normalize Optuna, Random/Grid, and exported trial columns to one schema."""
    normalized = frame.copy()
    score_source = next((name for name in _SCORE_ALIASES if name in normalized.columns), None)
    if score_source is None:
        raise ValueError("trial frame needs score_pct, value, or score")
    normalized["score_pct"] = pd.to_numeric(normalized[score_source], errors="coerce")

    if "trial" not in normalized.columns:
        normalized["trial"] = normalized["number"] if "number" in normalized.columns else range(len(normalized))

    for param_name, spec in param_specs.items():
        optuna_column = f"params_{param_name}"
        if param_name not in normalized.columns and optuna_column in normalized.columns:
            normalized[param_name] = normalized[optuna_column]
        if param_name not in normalized.columns:
            continue
        if spec.get("type") in {"int", "float"}:
            values = pd.to_numeric(normalized[param_name], errors="coerce")
            normalized[param_name] = values.round(8)
            if spec.get("type") == "int":
                normalized[param_name] = normalized[param_name].astype("Int64")
        else:
            normalized[param_name] = normalized[param_name].astype("string")

    for metric_name, aliases in _METRIC_ALIASES.items():
        source = next((column for column in aliases if column in normalized.columns), None)
        if source is not None:
            normalized[metric_name] = pd.to_numeric(normalized[source], errors="coerce")

    return normalized.dropna(subset=["score_pct"]).reset_index(drop=True)


def build_parameter_impact_tables(
    trials: pd.DataFrame,
    param_specs: Mapping[str, dict],
    *,
    account_label: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    """Build value-wise, pairwise, and overall trial summaries for one account."""
    frame = normalize_trial_frame(trials, param_specs)
    if frame.empty:
        raise ValueError(f"No completed trials available for {account_label}")
    grouped_frame = frame.copy()
    for parameter, spec in param_specs.items():
        width = spec.get("summary_bin_width")
        if width and parameter in grouped_frame.columns:
            numeric_values = pd.to_numeric(grouped_frame[parameter], errors="coerce")

            def _bin_label(value):
                if pd.isna(value):
                    return "missing"
                low = floor((float(value) + 1e-10) / width) * width
                high = min(low + width, float(spec.get("high", 1.0)))
                return f"{low:.2f}" if high <= low + 1e-10 else f"{low:.2f}–{high:.2f}"

            grouped_frame[parameter] = numeric_values.map(_bin_label)

    score_mean = float(frame["score_pct"].mean())
    metric_names = [name for name in _METRIC_ALIASES if name in frame.columns]
    overview = {
        "account": account_label,
        "trials": int(len(frame)),
        "mean_score_pct": score_mean,
        "median_score_pct": float(frame["score_pct"].median()),
        "std_score_pct": float(frame["score_pct"].std(ddof=0)),
        "best_score_pct": float(frame["score_pct"].max()),
        "worst_score_pct": float(frame["score_pct"].min()),
        "best_trial": int(frame.loc[frame["score_pct"].idxmax(), "trial"]),
    }
    overview.update({
        f"mean_{metric}": float(frame[metric].mean())
        for metric in metric_names
        if frame[metric].notna().any()
    })
    overview_df = pd.DataFrame([overview])

    impact_rows = []
    impact_tables: dict[str, pd.DataFrame] = {}
    for parameter, spec in param_specs.items():
        if parameter not in frame.columns:
            continue
        aggregations: dict[str, tuple[str, str]] = {
            "trials": ("score_pct", "size"),
            "mean_score_pct": ("score_pct", "mean"),
            "median_score_pct": ("score_pct", "median"),
            "std_score_pct": ("score_pct", "std"),
            "best_score_pct": ("score_pct", "max"),
            "worst_score_pct": ("score_pct", "min"),
        }
        for metric in metric_names:
            aggregations[f"mean_{metric}"] = (metric, "mean")
        grouped = (
            grouped_frame.groupby(parameter, dropna=False, observed=False)
            .agg(**aggregations)
            .reset_index()
        )
        grouped["delta_from_mean_pct"] = grouped["mean_score_pct"] - score_mean
        grouped.insert(0, "account", account_label)
        grouped.insert(1, "parameter", parameter)
        grouped = grouped.sort_values("mean_score_pct", ascending=False, kind="stable")
        impact_tables[parameter] = grouped
        impact_rows.extend(grouped.to_dict(orient="records"))

    impact_df = pd.DataFrame(impact_rows)
    if not impact_df.empty:
        sensitivity = (
            impact_df.groupby("parameter")["mean_score_pct"].agg(lambda values: values.max() - values.min())
            .sort_values(ascending=False)
            .rename("mean_score_range_pct")
            .reset_index()
        )
        sensitivity.insert(0, "account", account_label)
    else:
        sensitivity = pd.DataFrame(columns=["account", "parameter", "mean_score_range_pct"])

    pair_rows = []
    available_params = [name for name in param_specs if name in frame.columns]
    pair_metrics = ["score_pct"] + metric_names
    for left, right in combinations(available_params, 2):
        aggregations = {"trials": ("score_pct", "size")}
        aggregations.update({f"mean_{metric}": (metric, "mean") for metric in pair_metrics})
        grouped = grouped_frame.groupby([left, right], dropna=False, observed=False).agg(**aggregations).reset_index()
        grouped.insert(0, "account", account_label)
        grouped.insert(1, "parameter_a", left)
        grouped.insert(2, "parameter_b", right)
        pair_rows.extend(grouped.to_dict(orient="records"))
    pairwise_df = pd.DataFrame(pair_rows)
    frame["account"] = account_label
    frame = frame[["account", *[column for column in frame.columns if column != "account"]]]
    return overview_df, impact_df, pairwise_df, {
        "trials": frame,
        "sensitivity": sensitivity,
        "pairwise": pairwise_df,
        **impact_tables,
    }


def write_parameter_impact_report(
    *,
    output_dir: Path,
    trial_frames: Mapping[str, pd.DataFrame],
    param_specs: Mapping[str, dict],
    account_labels: Mapping[str, str] | None = None,
    score_label: str = "Objective score",
) -> dict[str, Path]:
    """Write an HTML dashboard, detailed CSVs, and an Excel analysis workbook."""
    output_dir.mkdir(parents=True, exist_ok=True)
    account_labels = account_labels or {}
    overviews, impacts, pairs, trial_details, sections = [], [], [], [], []

    for account_key, raw_frame in trial_frames.items():
        label = account_labels.get(account_key, account_key)
        overview, impact, pairwise, details = build_parameter_impact_tables(
            raw_frame, param_specs, account_label=label
        )
        overviews.append(overview)
        impacts.append(impact)
        pairs.append(pairwise)
        trial_details.append(details["trials"])
        cards = "".join(
            f'<div class="card"><span>{escape(str(key))} {escape(score_label)} (%)</span><strong>{value:.4f}%</strong></div>'
            for key, value in (
                ("best", overview.iloc[0]["best_score_pct"]),
                ("mean", overview.iloc[0]["mean_score_pct"]),
                ("worst", overview.iloc[0]["worst_score_pct"]),
            )
        )
        parameter_sections = []
        for parameter in param_specs:
            table = details.get(parameter)
            if table is None or table.empty:
                continue
            try:
                import plotly.express as px

                plot_trials = details["trials"][[parameter, "score_pct"]].dropna()
                figure = px.box(
                    plot_trials,
                    x=parameter,
                    y="score_pct",
                    points="all",
                    title=f"{parameter}: trial score distribution",
                    labels={parameter: parameter, "score_pct": f"{score_label} (%)"},
                )
                figure.update_layout(height=420, margin={"l": 40, "r": 20, "t": 60, "b": 50})
                plot_html = figure.to_html(
                    include_plotlyjs=False, full_html=False, config={"responsive": True}
                )
            except Exception as exc:
                plot_html = f"<p>파라미터 그래프를 만들 수 없습니다: {escape(str(exc))}</p>"
            display_columns = [
                column for column in (
                    parameter, "trials", "mean_score_pct", "median_score_pct",
                    "std_score_pct", "best_score_pct", "worst_score_pct",
                    "delta_from_mean_pct", "mean_fees", "mean_trades", "mean_win_rate",
                ) if column in table.columns
            ]
            parameter_sections.append(
                f"<details open><summary>{escape(parameter)} - 평균 성과 순</summary>"
                f"{plot_html}"
                f"{table[display_columns].to_html(index=False, classes='data', float_format=lambda x: f'{x:.4f}', border=0)}"
                "</details>"
            )

        best_trials = details["trials"].sort_values("score_pct", ascending=False).head(10)
        best_columns = [column for column in ["trial", *param_specs, "score_pct", "fees", "trades", "win_rate"] if column in best_trials.columns]
        top_table = best_trials[best_columns].to_html(index=False, classes="data", float_format=lambda x: f"{x:.4f}", border=0)
        sensitivity_table = details["sensitivity"].to_html(index=False, classes="data", float_format=lambda x: f"{x:.4f}", border=0)
        pairwise = details["pairwise"]
        if not pairwise.empty:
            robust_pairs = pairwise[pairwise["trials"] >= 2]
            if robust_pairs.empty:
                robust_pairs = pairwise
            pair_columns = [column for column in (
                "parameter_a", "parameter_b", *param_specs, "trials", "mean_score_pct",
                "mean_fees", "mean_trades", "mean_win_rate",
            ) if column in robust_pairs.columns]
            pairwise_table = robust_pairs.sort_values(
                "mean_score_pct", ascending=False, kind="stable"
            ).head(10)[pair_columns].to_html(
                index=False, classes="data", float_format=lambda x: f"{x:.4f}", border=0
            )
        else:
            pairwise_table = "<p>분석 가능한 파라미터 조합이 없습니다.</p>"
        sections.append(
            f"<section><h2>{escape(label)}</h2><div class='cards'>{cards}</div>"
            f"<h3>파라미터 영향도 (단일 값별 요약)</h3>{''.join(parameter_sections)}"
            f"<h3>관측된 평균 점수 범위</h3>{sensitivity_table}"
            f"<h3>두 파라미터 조합별 상위 결과 (반복 trial 우선)</h3>{pairwise_table}"
            f"<h3>상위 10개 trial</h3>{top_table}</section>"
        )

    overview_df = pd.concat(overviews, ignore_index=True) if overviews else pd.DataFrame()
    impact_df = pd.concat(impacts, ignore_index=True) if impacts else pd.DataFrame()
    pairwise_df = pd.concat(pairs, ignore_index=True) if pairs else pd.DataFrame()
    trials_df = pd.concat(trial_details, ignore_index=True) if trial_details else pd.DataFrame()

    html_path = output_dir / "parameter_impact.html"
    html_path.write_text(
        "<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
        "<title>Rebalancing parameter impact</title><style>"
        "body{font-family:Segoe UI,Arial,sans-serif;background:#f5f7fb;color:#172033;margin:0;padding:24px}"
        "main{max-width:1500px;margin:auto}section{background:white;border:1px solid #dce3ee;border-radius:12px;padding:20px;margin:18px 0}"
        ".cards{display:flex;gap:12px;flex-wrap:wrap}.card{background:#edf3ff;padding:12px 18px;border-radius:8px;min-width:140px}"
        ".card span,.card strong{display:block}.card span{color:#58657a;font-size:12px}.card strong{font-size:22px;margin-top:4px}"
        "details{margin:10px 0;border:1px solid #e3e8f0;border-radius:8px;padding:10px}summary{cursor:pointer;font-weight:600}"
        ".data{border-collapse:collapse;width:100%;margin-top:10px;font-size:13px}.data th,.data td{padding:7px 9px;border-bottom:1px solid #e7ebf1;text-align:right}"
        ".data th:first-child,.data td:first-child{text-align:left}.note{background:#fff8dc;padding:14px;border-radius:8px}"
        "</style><script src='https://cdn.plot.ly/plotly-latest.min.js'></script></head><body><main><h1>Fixed-ratio 튜닝: 파라미터별 결과 분석</h1>"
        f"<p>점수 기준: {escape(score_label)} (%)</p>"
        "<p class='note'>값별 평균은 이번 trial 표본에서의 관찰치이며 인과 효과나 미래 수익을 보장하지 않습니다. Optuna는 이전 trial 결과에 따라 다음 조합을 선택하므로 값별 표본 수가 다를 수 있습니다. 짧은 데이터 구간의 결과는 과최적화 가능성을 고려해 해석하세요.</p>"
        + "".join(sections)
        + "</main></body></html>",
        encoding="utf-8",
    )

    csv_paths = {
        "impact_csv": output_dir / "parameter_impact_values.csv",
        "pairwise_csv": output_dir / "parameter_pairwise.csv",
        "trials_csv": output_dir / "trials_detailed.csv",
    }
    impact_df.to_csv(csv_paths["impact_csv"], index=False, encoding="utf-8-sig")
    pairwise_df.to_csv(csv_paths["pairwise_csv"], index=False, encoding="utf-8-sig")
    trials_df.to_csv(csv_paths["trials_csv"], index=False, encoding="utf-8-sig")

    workbook_path = output_dir / "parameter_impact.xlsx"
    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        overview_df.to_excel(writer, sheet_name="account_overview", index=False)
        impact_df.to_excel(writer, sheet_name="parameter_values", index=False)
        pairwise_df.to_excel(writer, sheet_name="parameter_pairs", index=False)
        trials_df.to_excel(writer, sheet_name="all_trials", index=False)

    return {"html": html_path, "workbook": workbook_path, **csv_paths}


