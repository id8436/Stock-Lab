"""artifacts 패키지 — 백테스트 결과를 CSV/HTML/manifest 로 저장하는 분리된 빌더 모음.

기존 단일 파일 `backtest_artifacts.py` 가 너무 비대해 (785줄) 4개 모듈로 분할됨.
외부 호출자는 facade `from j3_infrastructure.back_test_method import save_backtest_artifacts` 사용.

내부 구성:
    formatters    - 텍스트/숫자 포맷, DataFrame 정규화
    figures       - Plotly Figure 빌더
    html_blocks   - HTML 부분 빌더 (카드, 테이블, 벤���마크, 메트릭/필터 헬퍼)
    report_builder - 전체 HTML 리포트 통합 + save_backtest_artifacts 진입점
"""
from .report_builder import save_backtest_artifacts

__all__ = ['save_backtest_artifacts']

