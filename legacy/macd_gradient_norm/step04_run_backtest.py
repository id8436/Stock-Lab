"""
step04: 백테스트 실행 (사람이 읽기 쉬운 메인 진입점)

흐름:
    1. step01_config 의 accounts/period 로드
    2. step03_02_params 의 strategy params 로드
    3. DB에서 데이터 로드
    4. config.ENABLE_WALK_FORWARD에 따라 sequential 또는 WFO 실행
    5. 시장 대비 비교 + HTML/CSV 저장
    6. 콘솔 요약 출력

복잡한 출력/저장/디스패치 로직은 ��두 phase01_infrastructure에 있다.
이 파일은 "사용자가 읽으면서 흐름을 따라가는 곳" 역할.
"""
from pathlib import Path

import step01_config as config
import step03_02_params as params_module

from legacy.macd_gradient_norm.step03_01_strategy_choice import FusedStrategy
from j3_infrastructure.back_test_method import (
    run_backtest_method,
    save_backtest_artifacts,
    build_market_return_comparison,
    print_run_header,
    print_account_summary,
    print_market_comparison,
    print_wfo_sections,
    print_artifact_paths,
)
from j3_infrastructure import UnifiedDBClient


# ==================== 사용자 설정 ====================
VERBOSE = True
TAKE_PROFIT = 5.0
STOP_LOSS = -3.0
AUTO_OPEN_HTML = True

RESULTS_DIR = Path(__file__).resolve().parent / "tunning_results"


# ==================== 유틸 함수 ====================

def load_data_from_db():
    """DB에서 전체 백테스트 데이터 로드 -> {(market, ticker): DataFrame}"""
    db = UnifiedDBClient(config.get_db_config)
    return db.load_backtest_data(
        accounts=config.accounts,
        start_time=config.start_time,
        end_time=config.end_time,
        verbose=VERBOSE,
        timeframe=getattr(config, "collect_timeframe", "5m"),
    )


def _load_wfo_tuning_module():
    """WFO에서 사용할 튜닝 설정 모듈 로드.

    this legacy strategy's step04_tuning_config 의
        get_optuna_params / check_constraints / calculate_objective
    를 그대로 재사용한다.
    """
    from legacy.macd_gradient_norm import step04_tuning_config as tuning_module
    return tuning_module


def run_backtest(all_data, strategy_params):
    """백테스트 실행 (sequential 또는 WFO 자동 선택).

    config.ENABLE_WALK_FORWARD 플래그로 분기.
    """
    use_wfo = bool(getattr(config, "ENABLE_WALK_FORWARD", False))

    common_kwargs = dict(
        all_data=all_data,
        strategy_params=strategy_params,
        strategy_factory=FusedStrategy,
        accounts=config.accounts,
        test_broker_factory=config.get_test_brokers,
        verbose=VERBOSE,
        take_profit=TAKE_PROFIT,
        stop_loss=STOP_LOSS,
    )

    if use_wfo:
        return run_backtest_method(
            method="walk_forward",
            **common_kwargs,
            wfo_config=getattr(config, "WFO_CONFIG", {}),
            tuning_config=_load_wfo_tuning_module(),
            backtest_config=config,
        )

    return run_backtest_method(method="sequential", **common_kwargs)


def save_results(all_data, result, market_comparison=None):
    """백테스트 결과를 CSV/HTML/manifest로 저장."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    return save_backtest_artifacts(
        all_data=all_data,
        result=result,
        output_root=RESULTS_DIR,
        auto_open=AUTO_OPEN_HTML,
        market_comparison=market_comparison,
    )


# ==================== 실행 ====================
if __name__ == "__main__":
    use_wfo = bool(getattr(config, "ENABLE_WALK_FORWARD", False))
    mode = "Walk-Forward Optimization (WFO)" if use_wfo else "Sequential"
    print_run_header(config.start_time, config.end_time, config.accounts, mode_label=mode)

    data = load_data_from_db()
    if not data:
        print("ERROR 데이터가 없습니다. step02_collect_data.py를 먼저 실행하세요.")
        raise SystemExit(1)

    # 1) 백테스트 실행
    result = run_backtest(data, params_module.params)

    # 2) 시장 대비 비교
    market_cmp = build_market_return_comparison(
        all_data=data,
        accounts=config.accounts,
        backtest_result=result,
    )

    # 3) 결과 저장 (HTML/CSV/manifest)
    saved_paths = save_results(data, result, market_comparison=market_cmp)

    # 4) 콘솔 요약 출력
    print_account_summary(result)
    print_market_comparison(market_cmp)
    print_wfo_sections(result)
    print_artifact_paths(saved_paths, manifest_path=RESULTS_DIR / "latest_manifest.json")
