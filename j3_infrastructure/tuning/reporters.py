"""Tuning result report builders.

HTML report utilities for tuning scope comparison and per-account breakdown.
Reusable across examples scripts and future tuning entry points.
"""

from __future__ import annotations

import html as _html
import re
from typing import Any, Dict, List


def _safe_name(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z._-]+", "_", str(text)).strip("_") or "item"


_BASE_CSS = """
body { font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #111827; color: #e5e7eb; }
.container { max-width: 1200px; margin: 0 auto; padding: 24px; }
.subtle { color: #9ca3af; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 16px 0 24px; }
.card { background: #1f2937; border-radius: 12px; padding: 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }
.label { color: #9ca3af; font-size: 13px; margin-bottom: 8px; }
.value { font-size: 20px; font-weight: 700; }
.panel { background: #1f2937; border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); }
.tab-buttons { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.tab-btn { background: #111827; color: #e5e7eb; border: 1px solid #374151; border-radius: 8px; padding: 8px 16px; cursor: pointer; font-size: 14px; }
.tab-btn.active { background: #2563eb; border-color: #2563eb; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }
.table { width: 100%; border-collapse: collapse; font-size: 14px; margin-bottom: 16px; }
.table th, .table td { padding: 10px 12px; border-bottom: 1px solid #374151; text-align: left; }
.table th { background: #111827; position: sticky; top: 0; }
"""

_TAB_JS = """
(function() {
    const buttons = document.querySelectorAll('.tab-btn');
    const panels = document.querySelectorAll('.tab-panel');
    function activate(targetId) {
        buttons.forEach(b => b.classList.toggle('active', b.getAttribute('data-tab-target') === targetId));
        panels.forEach(p => p.classList.toggle('active', p.id === targetId));
    }
    buttons.forEach(b => b.addEventListener('click', function() { activate(this.getAttribute('data-tab-target')); }));
    if (buttons.length > 0) activate(buttons[0].getAttribute('data-tab-target'));
})();
"""


def _html_frame(title: str, created_at: str, body_content: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8"/>
    <title>{_html.escape(title)}</title>
    <style>{_BASE_CSS}</style>
</head>
<body>
<div class="container">
    <h1>{_html.escape(title)}</h1>
    <p class="subtle">Generated at: {_html.escape(created_at)}</p>
    {body_content}
</div>
<script>{_TAB_JS}</script>
</body>
</html>
"""


def _scope_tab_panel(
    idx: int,
    scope: Dict[str, Any],
    row: Dict[str, Any],
    account_names: List[str],
) -> tuple[str, str]:
    """탭 버튼 HTML과 패널 HTML을 반환한다."""
    label = scope["scope"]
    tab_id = f"tab-{idx}-{_safe_name(label)}"
    is_active = " active" if idx == 0 else ""

    btn = (
        f'<button class="tab-btn{is_active}" data-tab-target="{_html.escape(tab_id)}">'
        f'{_html.escape(label)}</button>'
    )

    cards_html = "".join([
        f'<div class="card"><div class="label">튜닝 점수</div>'
        f'<div class="value">{scope["best_value"]:+.2f}%</div></div>',
        f'<div class="card"><div class="label">전체 수익률</div>'
        f'<div class="value">{row.get("overall_return", 0):+.2f}%</div></div>',
        f'<div class="card"><div class="label">전체 승률</div>'
        f'<div class="value">{row.get("overall_win_rate", 0):.1f}%</div></div>',
        f'<div class="card"><div class="label">수수료 합계</div>'
        f'<div class="value">{row.get("overall_fees", 0):,.0f}</div></div>',
        f'<div class="card"><div class="label">시행 횟수</div>'
        f'<div class="value">{scope["n_trials"]}</div></div>',
    ])

    acc_rows = ""
    for acc in account_names:
        ret = row.get(f"return__{acc}")
        wr = row.get(f"win_rate__{acc}")
        ret_str = f"{ret:+.2f}%" if ret is not None else "-"
        wr_str = f"{wr:.1f}%" if wr is not None else "-"
        acc_rows += (
            f"<tr><td>{_html.escape(acc)}</td>"
            f"<td>{ret_str}</td><td>{wr_str}</td></tr>"
        )
    acc_table = (
        f'<table class="table"><thead><tr><th>계좌</th><th>수익률</th><th>승률</th></tr></thead>'
        f"<tbody>{acc_rows}</tbody></table>"
        if account_names else "<p>계좌 정보 없음</p>"
    )

    param_rows = "".join(
        f"<tr><td>{_html.escape(str(k))}</td><td>{_html.escape(str(v))}</td></tr>"
        for k, v in scope["best_params"].items()
    )
    params_table = (
        f'<table class="table"><thead><tr><th>파라미터</th><th>값</th></tr></thead>'
        f"<tbody>{param_rows}</tbody></table>"
    )

    panel = f"""
    <div class="tab-panel{is_active}" id="{_html.escape(tab_id)}">
        <h3>{_html.escape(label)}</h3>
        <div class="cards">{cards_html}</div>
        <h4>계좌별 결과</h4>
        {acc_table}
        <h4>Best Params</h4>
        {params_table}
    </div>"""

    return btn, panel


def build_scope_comparison_html(
    *,
    scope_results: List[Dict[str, Any]],
    comparison_rows: List[Dict[str, Any]],
    account_names: List[str],
    created_at: str,
    parameter_impact_url: str = "",
) -> str:
    """스코프(global + 계좌별)별 탭으로 비교하는 HTML을 생성한다.

    account_names 개수에 따라 탭과 계좌별 결과 행이 자동으로 조정된다.
    """
    tab_buttons = []
    tab_panels = []

    for idx, (scope, row) in enumerate(zip(scope_results, comparison_rows)):
        btn, panel = _scope_tab_panel(idx, scope, row, account_names)
        tab_buttons.append(btn)
        tab_panels.append(panel)

    body = f"""
    {f'<p><a class="tab-btn" href="{_html.escape(parameter_impact_url, quote=True)}">파라미터별 성과 분석 열기 →</a></p>' if parameter_impact_url else ''}
    <div class="panel">
        <div class="tab-buttons">{"".join(tab_buttons)}</div>
        {"".join(tab_panels)}
    </div>"""

    return _html_frame("튜닝 스코프 비교", created_at, body)


def build_tuning_run_overview_html(
    *,
    account_entries: List[Dict[str, Any]],
    created_at: str,
    optuna_report_url: str = "",
    parameter_impact_url: str = "",
    walk_forward_report_url: str = "",
) -> str:
    """Create a tuning-oriented index without ranking accounts by best score."""
    links = []
    if optuna_report_url:
        links.append(
            f'<a class="tab-btn" href="{_html.escape(optuna_report_url, quote=True)}">'
            "Optuna 그래프 보고서 →</a>"
        )
    if parameter_impact_url:
        links.append(
            f'<a class="tab-btn" href="{_html.escape(parameter_impact_url, quote=True)}">'
            "파라미터별 점수 분포·영향 분석 →</a>"
        )
    if walk_forward_report_url:
        links.append(
            f'<a class="tab-btn" href="{_html.escape(walk_forward_report_url, quote=True)}">'
            "워크 포워드 결과 →</a>"
        )

    rows = []
    for entry in account_entries:
        training_report = entry.get("training_backtest_report", entry.get("best_backtest_report", ""))
        validation_report = entry.get("validation_backtest_report", "")
        training_link = (
            f'<a href="{_html.escape(training_report, quote=True)}">튜닝 구간 보고서</a>'
            if training_report else "-"
        )
        validation_link = (
            f'<a href="{_html.escape(validation_report, quote=True)}">검증 구간 보고서</a>'
            if validation_report else "-"
        )
        training_score = entry.get("training_score_pct")
        validation_score = entry.get("validation_score_pct")
        training_score_text = f"{float(training_score):.2f}%" if training_score is not None else "-"
        validation_score_text = f"{float(validation_score):.2f}%" if validation_score is not None else "-"
        training_window = entry.get("training_window") or {}
        validation_window = entry.get("validation_window") or {}

        def format_window(window):
            if not isinstance(window, dict):
                return "-"
            start = window.get("start_time")
            end_exclusive = window.get("end_time_exclusive")
            if not start or not end_exclusive:
                return "-"
            return f"[{start}, {end_exclusive})"

        validation_status = {
            "completed_independent": "완료 (독립)",
            "completed_non_independent": "완료 (비독립)",
            "pending_incomplete_window": "기간 종료 대기",
            "pending": "대기",
            "disabled": "사용 안 함",
        }.get(str(entry.get("validation_status", "")), str(entry.get("validation_status", "-")))
        rows.append(
            "<tr>"
            f"<td>{_html.escape(str(entry.get('account', entry.get('scope', ''))))}</td>"
            f"<td>{int(entry.get('n_trials', 0))}</td>"
            f"<td>{_html.escape(str(entry.get('method', '')))}</td>"
            f"<td>{_html.escape(format_window(training_window))}</td>"
            f"<td>{_html.escape(format_window(validation_window))}</td>"
            f"<td>{training_score_text}</td>"
            f"<td>{validation_score_text}</td>"
            f"<td>{_html.escape(validation_status)}</td>"
            f"<td>{training_link}<br/>{validation_link}</td>"
            "</tr>"
        )
    table = (
        '<table class="table"><thead><tr><th>계좌</th><th>시행 횟수</th>'
        f"<th>탐색 방법</th><th>튜닝 구간 [시작, 종료)</th><th>검증 구간 [시작, 종료)</th>"
        f"<th>튜닝 구간 평가액 / 초기자산</th>"
        f"<th>검증 구간 평가액 / 초기자산</th><th>검증 상태</th><th>보고서</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )
    body = (
        f'<div class="panel"><p class="subtle">각 계좌는 통화·시장 단위로 독립 튜닝됩니다. '
        "계좌 간 최고 수익률 순위는 만들지 않습니다.</p>"
        f"<div class='tab-buttons'>{''.join(links)}</div>{table}</div>"
    )
    return _html_frame("튜닝 실행 개요", created_at, body)
