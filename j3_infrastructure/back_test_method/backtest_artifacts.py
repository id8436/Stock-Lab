"""Backtest artifact writer (facade).

이 파일은 호환성 유지용 얇은 facade 입니다.
실제 구현은 [artifacts/](artifacts/) 패키지로 분리되어 있습니다.

분리 이력
---------
구 버전 (785줄, 단일 파일) -> 4개 모듈로 분할 (Phase 3, Cycle C7):
    artifacts/formatters.py       - 텍스트/숫자 포맷, DataFrame 정규화
    artifacts/figures.py          - Plotly Figure 빌더
    artifacts/html_blocks.py      - HTML 부분 빌더 + 메트릭/필터 헬퍼
    artifacts/report_builder.py   - 전체 HTML 리포트 + save_backtest_artifacts

외부 호출자는 변경 불필요:
    from j3_infrastructure.back_test_method import save_backtest_artifacts
"""
from .artifacts.report_builder import save_backtest_artifacts

# 하위 호환: 일부 코드가 모듈 내부 헬퍼를 직접 import 하던 경우를 위해
# 주요 심볼을 옛 이름(_underscore)으로도 노출.
from .artifacts.formatters import (
    safe_name as _safe_name,
    format_money as _format_money,
    format_money_with_ccy as _format_money_with_ccy,
    format_percent as _format_percent,
    ensure_datetime as _ensure_datetime,
    normalize_price_df as _normalize_price_df,
)
from .artifacts.figures import (
    BUY_MARKER,
    SELL_MARKER,
    build_ticker_figure as _build_ticker_figure,
    build_portfolio_figure as _build_portfolio_figure,
)
from .artifacts.html_blocks import (
    extract_account_portfolio_df as _extract_account_portfolio_df,
    calculate_mdd as _calculate_mdd,
    build_summary_cards as _summary_cards,
    build_currency_table_html as _build_currency_table_html,
    build_account_summary_cards as _build_account_summary_cards,
    filter_account_chart_links as _filter_account_chart_links,
    build_benchmark_section_html as _build_benchmark_section_html,
)

__all__ = ['save_backtest_artifacts']
