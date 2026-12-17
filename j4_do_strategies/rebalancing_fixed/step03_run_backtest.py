"""step03: 고정 비율 다중 계좌 리밸런싱 백테스트 실행."""
from pathlib import Path
from typing import Any, cast

import step01_config as config
from step02_collect_data import get_db_config
from j4_do_strategies.rebalancing_fixed.config_runtime import BACKTEST_RESULTS_DIR

from j3_infrastructure import (
    print_account_summary,
    print_artifact_paths,
    print_run_header,
    run_portfolio_rebalancing_backtest,
    save_backtest_artifacts,
)
from j3_infrastructure import UnifiedDBClient


# 상세 체결 로그 출력 여부. 대량 일봉 데이터에서는 False가 콘솔을 간결하게 합니다.
VERBOSE = True
# 백테스트 HTML 보고서를 기본 브라우저에서 자동으로 열지 여부(서버/자동 실행은 False 권장).
AUTO_OPEN_HTML = False
# 백테스트 산출물과 latest_manifest.json을 저장할 폴더.
RESULTS_DIR = BACKTEST_RESULTS_DIR


def load_data_from_db():
    db = UnifiedDBClient(get_db_config)
    try:
        return db.load_backtest_data(
            accounts=config.accounts,
            start_time=config.start_time,
            end_time=config.end_time,
            verbose=VERBOSE,
            timeframe=config.collect_timeframe,
        )
    finally:
        db.close()


def main() -> None:
    print_run_header(
        config.start_time,
        config.end_time,
        config.accounts,
        mode_label="Fixed Ratio Rebalancing",
    )
    data = load_data_from_db()
    if not data:
        print("ERROR 데이터가 없습니다. step02_collect_data.py를 먼저 실행하세요.")
        raise SystemExit(1)

    result = run_portfolio_rebalancing_backtest(
        all_data=cast(dict[tuple[str, str], Any], data),
        accounts=config.accounts,
        test_broker_factory=config.get_test_brokers,
        verbose=VERBOSE,
    )
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saved_paths = save_backtest_artifacts(
        all_data=data,
        result=result,
        output_root=RESULTS_DIR,
        auto_open=AUTO_OPEN_HTML,
    )
    print_account_summary(result)
    print_artifact_paths(saved_paths, manifest_path=RESULTS_DIR / "latest_manifest.json")


if __name__ == "__main__":
    main()



