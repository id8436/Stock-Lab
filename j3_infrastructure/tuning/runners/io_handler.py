"""입출력 처리 (데이터 로드, 백테스트 실행, 결과 저장)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from ..utils import extract_risk_params
from j3_infrastructure.back_test_method import (
    save_backtest_artifacts,
    resolve_backtest_method,
)
from j3_infrastructure.database.db_client.unified_db_client import UnifiedDBClient


def load_backtest_inputs(backtest_config: Any) -> Optional[Tuple[Dict[Any, Any], Dict[str, Any]]]:
    """백테스트 데이터 및 브로커 로드."""
    print("📥 백테스트 데이터 로드 중...")
    db = UnifiedDBClient(backtest_config.get_db_config)
    try:
        backtest_data = db.load_backtest_data(
            accounts=backtest_config.accounts,
            start_time=backtest_config.start_time,
            end_time=backtest_config.end_time,
            verbose=True,
            timeframe=getattr(backtest_config, "collect_timeframe", "5m"),
        )
    finally:
        db.close()
    if not backtest_data:
        print("❌ 백테스트 데이터가 없습니다. step02_collect_data.py를 먼저 실행하세요.")
        return None

    print("✅ 데이터 로드 완료\n")
    test_brokers = backtest_config.get_test_brokers()
    print(f"🏦 TestBroker 생성 완료: {list(test_brokers.keys())}")
    for name, tb in test_brokers.items():
        print(f"   [{name}] {tb}")
    print()
    return backtest_data, test_brokers


def run_best_backtest(
    best_params: Dict[str, Any],
    backtest_data: Dict[Any, Any],
    test_brokers: Dict[str, Any],
    results_dir: Path,
    fused_strategy_class: type,
    backtest_config: Any,
    tuning_config: Any,
    backtest_method: Callable = None,
) -> Dict[str, str]:
    """최고 파라미터로 최종 백테스트 실행.

    Args:
        best_params: 최적화된 파라미터
        backtest_data: 백테스트 데이터
        test_brokers: 테스트 브로커들
        results_dir: 결과 저장 디렉토리
        fused_strategy_class: 전략 클래스
        backtest_config: 백테스트 설정
        tuning_config: 튜닝 설정 (FINAL_BACKTEST_METHOD, FINAL_BACKTEST_VERBOSE 포함)
        backtest_method: 명시적 백테스트 메서드 (선택사항, tuning_config 우선)
    """
    print("\n🧪 최고 파라미터로 최종 백테스트 실행 중...")
    take_profit, stop_loss = extract_risk_params(best_params)

    # 백테스트 방식 결정 (공통 디스패처 사용)
    method_name = getattr(tuning_config, 'FINAL_BACKTEST_METHOD', 'sequential')
    resolved_backtest_method = resolve_backtest_method(method=method_name, explicit_method=backtest_method)
    final_backtest_verbose = bool(getattr(tuning_config, 'FINAL_BACKTEST_VERBOSE', True))

    print(f"📋 백테스트 방식: {method_name}")

    best_result = resolved_backtest_method(
        all_data=backtest_data,
        strategy_params=best_params,
        strategy_factory=fused_strategy_class,
        accounts=backtest_config.accounts,
        test_brokers=test_brokers,
        verbose=final_backtest_verbose,
        take_profit=take_profit,
        stop_loss=stop_loss,
    )

    backtest_artifacts = save_backtest_artifacts(
        all_data=backtest_data,
        result=best_result,
        output_root=results_dir / "best_backtest_reports",
        auto_open=bool(getattr(tuning_config, "AUTO_OPEN_BEST_BACKTEST_HTML", False)),
    )
    print(f"📈 최고 파라미터 백테스트 리포트: {backtest_artifacts['report_html']}")
    return backtest_artifacts

