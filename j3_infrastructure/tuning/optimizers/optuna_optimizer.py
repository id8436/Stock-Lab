"""
Optuna optimization method for hyperparameter tuning.

Implements Bayesian optimization using Optuna for efficient parameter search.
"""
def build_optuna_report_body(study, study_name, n_trials, score_label="Objective score"):
    """Optuna 리포트 본문만 반환 (full HTML 래퍼 없음, 탭 패널 삽입용)."""
    import pandas as pd
    from optuna.visualization import (
        plot_optimization_history,
        plot_param_importances,
        plot_contour,
        plot_parallel_coordinate,
        plot_slice,
        plot_edf,
        plot_rank,
        plot_timeline,
    )

    def _safe_plot(plot_func, fallback_message):
        try:
            return plot_func().to_html(include_plotlyjs=False, full_html=False)
        except Exception as e:
            return f"<p>{fallback_message} ({e})</p>"

    trials_df = study.trials_dataframe()
    counts = trials_df["state"].value_counts().to_dict() if "state" in trials_df.columns else {}
    complete_count = counts.get("COMPLETE", 0)
    if complete_count > 0:
        best_trial = study.best_trial
        best_value = f"{best_trial.value:.6f}"
        best_trial_num = str(best_trial.number)
        best_params = study.best_params
    else:
        best_value = "N/A"
        best_trial_num = "N/A"
        best_params = {}

    summary_rows = [
        ("Study", study_name),
        ("Direction", study.direction.name),
        ("Trials", n_trials),
        ("Complete", complete_count),
        ("Pruned", counts.get("PRUNED", 0)),
        ("Failed", counts.get("FAIL", 0)),
        (f"Best Value ({score_label}, %)", best_value),
        ("Best Trial", best_trial_num),
    ]
    summary_table = pd.DataFrame(summary_rows, columns=["Key", "Value"]).to_html(index=False, escape=False)
    best_params_table = (
        pd.DataFrame([{"param": k, "value": v} for k, v in best_params.items()]).to_html(index=False, escape=False)
        if best_params else "<p>No best params (no COMPLETE trial).</p>"
    )
    display_cols = [c for c in trials_df.columns if not c.startswith("user_attrs")]
    trials_table = trials_df[display_cols].rename(
        columns={"value": f"value ({score_label}, %)"}
    ).to_html(index=False, escape=False)

    history_html = _safe_plot(lambda: plot_optimization_history(study), "Optimization history unavailable")
    edf_html = _safe_plot(lambda: plot_edf(study), "Empirical distribution plot unavailable")
    importance_html = _safe_plot(lambda: plot_param_importances(study), "Parameter importance unavailable")
    contour_html = _safe_plot(lambda: plot_contour(study), "Contour plot unavailable")
    parallel_html = _safe_plot(lambda: plot_parallel_coordinate(study), "Parallel coordinate unavailable")
    slice_html = _safe_plot(lambda: plot_slice(study), "Slice plot unavailable")
    rank_html = _safe_plot(lambda: plot_rank(study), "Parameter rank plot unavailable")
    timeline_html = _safe_plot(lambda: plot_timeline(study), "Trial timeline unavailable")

    return f"""
<section><h2>Summary</h2>{summary_table}</section>
<section><h2>Best Params</h2>{best_params_table}</section>
<section>
<h2>Plots</h2>
<details open><summary>Optimization History</summary>{history_html}</details>
<details><summary>Empirical Distribution Function (EDF)</summary>{edf_html}</details>
<details><summary>Parameter Importance</summary>{importance_html}</details>
<details><summary>Contour</summary>{contour_html}</details>
<details><summary>Parallel Coordinate</summary>{parallel_html}</details>
<details><summary>Slice Plot</summary>{slice_html}</details>
<details><summary>Parameter Rank</summary>{rank_html}</details>
<details><summary>Trial Timeline</summary>{timeline_html}</details>
</section>
<section><h2>Trials Table</h2><details><summary>All Trials</summary>{trials_table}</details></section>
"""


def build_combined_optuna_report(
    studies_info,
    timestamp,
    results_dir,
    filename_prefix="combined",
    score_label="Objective score",
):
    """모든 스코프의 Optuna study를 탭 전환 방식으로 하나의 HTML에 통합 저장.

    Parameters
    ----------
    studies_info : list of dict
        Keys per item: 'study', 'study_name', 'scope_label', 'n_trials'
    """
    import re

    def _safe_id(text):
        return re.sub(r"[^0-9A-Za-z._-]+", "_", str(text)).strip("_") or "item"

    tab_buttons, tab_panels = [], []
    for idx, info in enumerate(studies_info):
        body = build_optuna_report_body(
            info["study"], info["study_name"], info["n_trials"], score_label=score_label
        )
        tab_id = f"opt-tab-{idx}-{_safe_id(info['scope_label'])}"
        active = " active" if idx == 0 else ""
        tab_buttons.append(
            f'<button class="tab-btn{active}" data-tab-target="{tab_id}">{info["scope_label"]}</button>'
        )
        tab_panels.append(f'<div class="tab-panel{active}" id="{tab_id}">{body}</div>')

    html_path = results_dir / f"{filename_prefix}_{timestamp}_optuna_report.html"
    html_content = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Optuna Combined Report</title>
<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
<style>
body {{ font-family: Arial, sans-serif; margin: 20px; }}
section {{ margin-bottom: 24px; }}
summary {{ cursor: pointer; font-weight: bold; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 6px; text-align: left; }}
.tab-buttons {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
.tab-btn {{ background: #f3f4f6; color: #111; border: 1px solid #d1d5db; border-radius: 8px; padding: 8px 16px; cursor: pointer; font-size: 14px; }}
.tab-btn.active {{ background: #2563eb; color: #fff; border-color: #2563eb; }}
.tab-panel {{ display: none; }}
.tab-panel.active {{ display: block; }}
</style></head>
<body>
<h1>Optuna Combined Report</h1>
<p>Timestamp: {timestamp}</p>
<div class="tab-buttons">{"".join(tab_buttons)}</div>
{"".join(tab_panels)}
<script>
(function() {{
    const buttons = document.querySelectorAll('.tab-btn');
    function activate(id) {{
        buttons.forEach(b => b.classList.toggle('active', b.getAttribute('data-tab-target') === id));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === id));
    }}
    buttons.forEach(b => b.addEventListener('click', function() {{ activate(this.getAttribute('data-tab-target')); }}));
    if (buttons.length > 0) activate(buttons[0].getAttribute('data-tab-target'));
}})();
</script>
</body></html>"""

    html_path.write_text(html_content, encoding="utf-8")
    return html_path


def build_html_report(study, study_name, timestamp, n_trials, results_dir, score_label="Objective score"):
    """Build a single HTML report for an Optuna study."""
    import pandas as pd
    from optuna.visualization import (
        plot_optimization_history,
        plot_param_importances,
        plot_contour,
        plot_parallel_coordinate,
        plot_slice,
        plot_edf,
        plot_rank,
        plot_timeline,
    )

    html_path = results_dir / f"{study_name}_{timestamp}_report.html"

    def _safe_plot(plot_func, fallback_message):
        try:
            return plot_func().to_html(include_plotlyjs=False, full_html=False)
        except Exception as e:
            return f"<p>{fallback_message} ({e})</p>"

    # Summary
    trials_df = study.trials_dataframe()
    counts = trials_df["state"].value_counts().to_dict() if "state" in trials_df.columns else {}
    complete_count = counts.get("COMPLETE", 0)
    if complete_count > 0:
        best_trial = study.best_trial
        best_value = f"{best_trial.value:.6f}"
        best_trial_num = str(best_trial.number)
        best_params = study.best_params
    else:
        best_value = "N/A"
        best_trial_num = "N/A"
        best_params = {}

    summary_rows = [
        ("Study", study_name),
        ("Timestamp", timestamp),
        ("Direction", study.direction.name),
        ("Trials", n_trials),
        ("Complete", complete_count),
        ("Pruned", counts.get("PRUNED", 0)),
        ("Failed", counts.get("FAIL", 0)),
        (f"Best Value ({score_label}, %)", best_value),
        ("Best Trial", best_trial_num),
    ]

    summary_table = pd.DataFrame(summary_rows, columns=["Key", "Value"]).to_html(
        index=False, escape=False
    )

    # Best params
    best_params_table = pd.DataFrame(
        [{"param": k, "value": v} for k, v in best_params.items()]
    ).to_html(index=False, escape=False) if best_params else "<p>No best params (no COMPLETE trial).</p>"

    # Trials table
    display_cols = [c for c in trials_df.columns if not c.startswith("user_attrs")]
    trials_table = trials_df[display_cols].rename(
        columns={"value": f"value ({score_label}, %)"}
    ).to_html(index=False, escape=False)

    # Plots
    history_html = plot_optimization_history(study).to_html(
        include_plotlyjs="cdn", full_html=False
    )
    edf_html = _safe_plot(lambda: plot_edf(study), "Empirical distribution plot unavailable")
    importance_html = _safe_plot(lambda: plot_param_importances(study), "Parameter importance plot unavailable")
    contour_html = _safe_plot(lambda: plot_contour(study), "Contour plot unavailable")
    parallel_html = _safe_plot(lambda: plot_parallel_coordinate(study), "Parallel coordinate plot unavailable")
    slice_html = _safe_plot(lambda: plot_slice(study), "Slice plot unavailable")
    rank_html = _safe_plot(lambda: plot_rank(study), "Parameter rank plot unavailable")
    timeline_html = _safe_plot(lambda: plot_timeline(study), "Trial timeline unavailable")

    html_content = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Optuna Report</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 20px; }}
section {{ margin-bottom: 24px; }}
summary {{ cursor: pointer; font-weight: bold; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 6px; text-align: left; }}
</style></head>
<body>
<h1>Optuna Tuning Report</h1>
<section>
<h2>Summary</h2>
{summary_table}
</section>
<section>
<h2>Best Params</h2>
{best_params_table}
</section>
<section>
<h2>Plots</h2>
<details open><summary>Optimization History</summary>{history_html}</details>
<details><summary>Empirical Distribution Function (EDF)</summary>{edf_html}</details>
<details><summary>Parameter Importance</summary>{importance_html}</details>
<details><summary>Contour</summary>{contour_html}</details>
<details><summary>Parallel Coordinate</summary>{parallel_html}</details>
<details><summary>Slice Plot</summary>{slice_html}</details>
<details><summary>Parameter Rank</summary>{rank_html}</details>
<details><summary>Trial Timeline</summary>{timeline_html}</details>
</section>
<section>
<h2>Trials Table</h2>
<details><summary>All Trials</summary>{trials_table}</details>
</section>
</body></html>"""

    html_path.write_text(html_content, encoding="utf-8")
    return html_path

