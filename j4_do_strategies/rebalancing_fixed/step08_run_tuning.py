"""Run fixed-ratio rebalancing tuning using the shared phase01 tuning engine."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import sys
from types import SimpleNamespace
import webbrowser

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CURRENT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from j3_infrastructure.tuning import (
    load_backtest_inputs,
    load_module_from_path,
    print_header,
    print_best_params,
    resolve_tuning_method,
    run_tuning_once,
    safe_name,
    write_independent_tuning_excel,
    build_tuning_run_overview_html,
    write_json,
    write_parameter_impact_report,
)
from j3_infrastructure.back_test_method import save_backtest_artifacts
from j3_infrastructure import (
    build_combined_optuna_report,
    build_validation_windows,
    collect_from_config,
    inspect_data_coverage,
    overlaps_previously_inspected_period,
    slice_backtest_data,
    validation_window_is_complete,
)
from j4_do_strategies.rebalancing_fixed.step09_walk_forward import (
    _build_offline_test_brokers,
    run_fixed_ratio_walk_forward,
)
from j4_do_strategies.rebalancing_fixed.config_runtime import TUNING_RESULTS_DIR


def _load_backtest_config():
    """Load this strategy's account setup and SQLite config getter."""
    backtest_config = load_module_from_path(
        "rebalancing_fixed_backtest_config", CURRENT_DIR / "step01_config.py"
    )
    # step02_collect_data.py imports step01_config by its script-local name.
    sys.modules["step01_config"] = backtest_config
    collector = load_module_from_path(
        "rebalancing_fixed_data_collector", CURRENT_DIR / "step02_collect_data.py"
    )
    return SimpleNamespace(
        accounts=backtest_config.accounts,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        collect_timeframe=backtest_config.collect_timeframe,
        broker_match=backtest_config.broker_match,
        get_test_brokers=backtest_config.get_test_brokers,
        get_db_config=collector.get_db_config,
    )


def _load_data_with_preflight(backtest_config, tuning_config):
    """Load requested data, collect missing coverage once, and verify again."""
    loaded = load_backtest_inputs(backtest_config)
    data = loaded[0] if loaded is not None else {}
    issues = inspect_data_coverage(
        accounts=backtest_config.accounts,
        backtest_data=data,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        timeframe=backtest_config.collect_timeframe,
    )
    if not issues:
        return loaded

    print("\n⚠️ 요청 구간 데이터가 불완전합니다:")
    for issue in issues:
        print(f"  - {issue['market']}/{issue['ticker']}: {issue['reason']}")
    if not bool(getattr(tuning_config, "AUTO_COLLECT_MISSING_DATA", True)):
        raise RuntimeError(
            "요청 구간 데이터가 불완전하고 AUTO_COLLECT_MISSING_DATA=False입니다. "
            "이 전략 폴더의 step02_collect_data.py를 실행하거나 설정을 확인하세요."
        )

    missing_pairs = {
        (issue["market"], issue["ticker"])
        for issue in issues
        if issue.get("market") and issue.get("ticker")
    }
    if not missing_pairs:
        raise RuntimeError(
            "수집 가능한 티커가 없는 데이터 구간입니다. start_time과 현재 시각을 확인하세요."
        )
    collection_accounts = deepcopy(backtest_config.accounts)
    for account in collection_accounts.values():
        market = account["market"]
        configured_tickers = list(account.get("rebalance", {}).get("target_weights", {}))
        missing_tickers = [
            ticker for ticker in configured_tickers if (market, ticker) in missing_pairs
        ]
        account["buy_watch_tickers"] = missing_tickers
        account["sell_watch_tickers"] = missing_tickers
    collection_config = SimpleNamespace(
        accounts=collection_accounts,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        collect_timeframe=backtest_config.collect_timeframe,
        broker_match=backtest_config.broker_match,
    )
    print("\n📥 부족한 기간을 공용 데이터 수집 경로로 보충합니다...")
    collect_from_config(collection_config, db_config_getter=backtest_config.get_db_config)
    loaded = load_backtest_inputs(backtest_config)
    data = loaded[0] if loaded is not None else {}
    remaining_issues = inspect_data_coverage(
        accounts=backtest_config.accounts,
        backtest_data=data,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        timeframe=backtest_config.collect_timeframe,
    )
    if remaining_issues:
        print("\n⚠️ 수집 후에도 일부 종목의 데이터가 불완전합니다. 해당 계좌를 제외합니다:")
        for issue in remaining_issues:
            print(f"  - {issue['market']}/{issue['ticker']}: {issue['reason']}")
    return loaded


def _require_window_data(backtest_data, accounts, label):
    """Fail early if a configured target ticker has no bars in a split window."""
    missing = []
    for account_name, account in accounts.items():
        for ticker in account.get("rebalance", {}).get("target_weights", {}):
            frame = backtest_data.get((account["market"], ticker))
            if frame is None or frame.empty:
                missing.append(f"{account_name}/{account['market']}/{ticker}")
    if missing:
        raise ValueError(f"{label} 구간에 데이터가 없는 목표 종목: {', '.join(missing)}")


def _format_window(periods, start_key, end_key):
    start = periods[start_key]
    end_exclusive = periods[end_key]
    return {
        "start_time": start.isoformat(sep=" "),
        "end_time_exclusive": end_exclusive.isoformat(sep=" "),
        "end_time_inclusive": (end_exclusive - timedelta(seconds=1)).isoformat(sep=" "),
    }


def _configure_console_output() -> None:
    """Keep Windows legacy-codepage consoles from failing on decorative log symbols."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(errors="replace")


def main() -> None:
    _configure_console_output()
    parser = argparse.ArgumentParser(description="Tune and optionally WFO-test fixed-ratio rebalancing.")
    parser.add_argument("--offline", action="store_true", help="Never collect data or connect broker APIs.")
    parser.add_argument("--database-path", type=Path, help="Use this SQLite database instead of the configured one.")
    parser.add_argument("--output-dir", type=Path, help="Write run artifacts to this directory.")
    parser.add_argument(
        "--trials",
        type=int,
        help="Override main Optuna/Random trial count per account for this run (Grid always checks every combination).",
    )
    parser.add_argument(
        "--walk-forward-trials",
        type=int,
        help="Override Optuna/Random trials per account and WFO training window (Grid checks every combination).",
    )
    parser.add_argument(
        "--method",
        choices=("optuna", "random", "grid"),
        help="Override the search method for this run: optuna, random, or exhaustive grid.",
    )
    parser.add_argument(
        "--walk-forward",
        dest="walk_forward",
        action="store_true",
        help="Run WFO for this invocation even if ENABLE_WALK_FORWARD is False in config.",
    )
    parser.add_argument(
        "--no-walk-forward",
        dest="walk_forward",
        action="store_false",
        help="Skip WFO for this invocation even if it is enabled in config.",
    )
    parser.set_defaults(walk_forward=None)
    args = parser.parse_args()
    if args.trials is not None and args.trials <= 0:
        parser.error("--trials must be greater than zero")
    if args.walk_forward_trials is not None and args.walk_forward_trials <= 0:
        parser.error("--walk-forward-trials must be greater than zero")

    tuning_config = load_module_from_path(
        "rebalancing_fixed_tuning_config", CURRENT_DIR / "step07_tunning_config.py"
    )
    backtest_config = _load_backtest_config()
    if args.method:
        tuning_config.TUNING_METHOD = args.method
    if args.offline:
        tuning_config.AUTO_COLLECT_MISSING_DATA = False
        backtest_config.get_test_brokers = lambda: _build_offline_test_brokers(
            backtest_config.accounts
        )
    if args.database_path is not None:
        backtest_config.get_db_config = lambda: {
            "type": "sqlite",
            "config": {"database_path": str(args.database_path.resolve())},
        }
    method = resolve_tuning_method(tuning_config)
    n_trials = int(args.trials if args.trials is not None else tuning_config.N_TRIALS)
    if not bool(getattr(tuning_config, "ENABLE_PER_ACCOUNT_TUNING", True)):
        raise ValueError(
            "계좌별 통화가 다를 수 있어 혼합 통화 global tuning은 지원하지 않습니다. "
            "ENABLE_PER_ACCOUNT_TUNING을 True로 설정하세요."
        )

    print_header(method, n_trials, tuning_config.STUDY_NAME)
    loaded = _load_data_with_preflight(backtest_config, tuning_config)
    if loaded is None:
        return
    backtest_data, all_brokers = loaded

    coverage_issues = inspect_data_coverage(
        accounts=backtest_config.accounts,
        backtest_data=backtest_data,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        timeframe=backtest_config.collect_timeframe,
    )
    incomplete_tickers = {
        (issue["market"], issue["ticker"])
        for issue in coverage_issues
        if issue.get("market") and issue.get("ticker")
    }
    accounts_with_data = {}
    skipped_accounts = []
    for account_name, account in backtest_config.accounts.items():
        target_tickers = account.get("rebalance", {}).get("target_weights", {})
        missing_tickers = [
            ticker
            for ticker in target_tickers
            if (account["market"], ticker) in incomplete_tickers
            or (account["market"], ticker) not in backtest_data
            or backtest_data[(account["market"], ticker)].empty
        ]
        if missing_tickers:
            skipped_accounts.append({
                "account": account_name,
                "market": account["market"],
                "missing_tickers": missing_tickers,
                "reason": "required ticker data coverage is incomplete",
            })
            print(f"WARN [{account_name}] 데이터 누락으로 튜닝 제외: {missing_tickers}")
            continue
        accounts_with_data[account_name] = account

    if not accounts_with_data:
        print("ERROR 튜닝 가능한 계좌가 없습니다. 수집된 데이터와 관심 종목을 확인하세요.")
        return
    backtest_config.accounts = accounts_with_data

    validation_enabled = bool(getattr(tuning_config, "ENABLE_FIXED_VALIDATION", True))
    periods = None
    training_data = backtest_data
    validation_data = None
    validation_complete = False
    validation_independent = False
    if validation_enabled:
        periods = build_validation_windows(
            start_time=backtest_config.start_time,
            end_time=backtest_config.end_time,
            tuning_period=tuning_config.TUNING_PERIOD,
            validation_period=tuning_config.VALIDATION_PERIOD,
            training_start_time=getattr(tuning_config, "TRAINING_START_TIME", None),
            training_cutoff_time=getattr(tuning_config, "TRAINING_CUTOFF_TIME", None),
            validation_end_time=getattr(tuning_config, "VALIDATION_END_TIME", None),
        )
        training_data = slice_backtest_data(
            backtest_data,
            start_time=periods["training_start"],
            end_time_exclusive=periods["training_end_exclusive"],
        )
        validation_data = slice_backtest_data(
            backtest_data,
            start_time=periods["validation_start"],
            end_time_exclusive=periods["validation_end_exclusive"],
        )
        validation_complete = validation_window_is_complete(
            periods["validation_end_exclusive"]
        )
        validation_independent = not overlaps_previously_inspected_period(
            periods["validation_start"],
            periods["validation_end_exclusive"],
            getattr(tuning_config, "INSPECTED_DATA_RANGES", ()),
        )
        _require_window_data(training_data, backtest_config.accounts, "튜닝")
        if validation_complete:
            _require_window_data(validation_data, backtest_config.accounts, "검증")
        else:
            print("\n⏳ 검증 구간이 아직 끝나지 않았습니다. 완료 전까지 검증 성과는 보류 상태로 남깁니다.")
        if not validation_independent:
            print("\n⚠️ 검증 구간이 이미 확인/튜닝에 사용된 기간과 겹쳐 독립 검증이 아닙니다.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_dir = args.output_dir or TUNING_RESULTS_DIR / f"{tuning_config.STUDY_NAME}_{timestamp}"
    results_dir = results_dir.resolve()
    results_dir.mkdir(parents=True, exist_ok=True)
    scope_results = []
    account_results = []
    overview_entries = []

    try:
        for account_index, (account_name, account) in enumerate(backtest_config.accounts.items(), start=1):
            scope = f"account:{account_name}"
            account_key = (
                f"{account_index:02d}_{safe_name(account['market'])}_"
                f"{safe_name(account.get('payment_currency', 'currency'))}"
            )
            scope_dir = results_dir / account_key
            scope_dir.mkdir(parents=True, exist_ok=True)
            scoped_config = SimpleNamespace(accounts={account_name: deepcopy(account)})
            scoped_brokers = {account_name: all_brokers[account_name]}
            tuning_config.configure_account_tuning(account["rebalance"]["target_weights"])
            per_account_trials = getattr(tuning_config, "PER_ACCOUNT_TRIALS", None)
            trials = int(per_account_trials) if per_account_trials is not None else n_trials
            study_name = f"{tuning_config.STUDY_NAME}__{account_key}"

            result = run_tuning_once(
                scope_label=scope,
                scoped_study_name=study_name,
                scoped_backtest_config=scoped_config,
                n_trials=trials,
                random_seed=int(getattr(tuning_config, "RANDOM_SEED", 42)),
                tuning_method=method,
                results_dir=scope_dir,
                backtest_data=training_data,
                test_brokers=scoped_brokers,
                save_optuna_db=bool(getattr(tuning_config, "SAVE_OPTUNA_DB", False)),
                tuning_config=tuning_config,
                fused_strategy_class=object,
            )
            result["best_params"] = tuning_config.decode_tuned_params(
                result["best_params"], tickers=list(account["rebalance"]["target_weights"])
            )
            result["trials_df"] = tuning_config.add_target_weight_columns(
                result.get("trials_df"), tickers=list(account["rebalance"]["target_weights"])
            )
            scope_results.append(result)
            score_label = getattr(tuning_config, "SCORE_LABEL", "수익률")
            print_best_params(result["best_value"], result["best_params"], score_label=score_label)

            best_result = tuning_config.execute_backtest(
                params=result["best_params"],
                backtest_data=training_data,
                test_brokers=scoped_brokers,
                backtest_config=scoped_config,
                verbose=bool(getattr(tuning_config, "FINAL_BACKTEST_VERBOSE", False)),
            )
            artifacts = save_backtest_artifacts(
                all_data=training_data,
                result=best_result,
                output_root=scope_dir / "best_backtest_reports",
                auto_open=bool(getattr(tuning_config, "AUTO_OPEN_BEST_BACKTEST_HTML", False)),
            )
            account_result = best_result.get("per_account", {}).get(account_name, {})
            initial_value = float(account_result.get("initial", 0.0))
            final_value = float(account_result.get("final", 0.0))
            training_score_pct = tuning_config.calculate_objective_from_result(best_result)
            validation_result = None
            validation_artifacts = None
            validation_account_result = {}
            validation_score_pct = None
            validation_status = "disabled" if not validation_enabled else "pending"
            if validation_enabled and validation_complete:
                validation_result = tuning_config.execute_backtest(
                    params=result["best_params"],
                    backtest_data=validation_data,
                    test_brokers=scoped_brokers,
                    backtest_config=scoped_config,
                    verbose=bool(getattr(tuning_config, "FINAL_BACKTEST_VERBOSE", False)),
                )
                validation_artifacts = save_backtest_artifacts(
                    all_data=validation_data,
                    result=validation_result,
                    output_root=scope_dir / "validation_backtest_reports",
                    auto_open=False,
                )
                validation_account_result = validation_result.get("per_account", {}).get(account_name, {})
                validation_score_pct = tuning_config.calculate_objective_from_result(validation_result)
                validation_status = (
                    "completed_independent" if validation_independent
                    else "completed_non_independent"
                )
            elif validation_enabled:
                validation_status = "pending_incomplete_window"

            training_window = (
                _format_window(periods, "training_start", "training_end_exclusive")
                if periods else None
            )
            validation_window = (
                _format_window(periods, "validation_start", "validation_end_exclusive")
                if periods else None
            )
            result["training_score_pct_of_initial"] = training_score_pct
            result["validation_score_pct_of_initial"] = validation_score_pct
            result["validation_status"] = validation_status
            result["training_window"] = training_window
            result["validation_window"] = validation_window
            account_results.append({
                "scope": scope,
                "source_study_name": study_name,
                "best_value_in_scope": result["best_value"],
                "score_label": score_label,
                "ending_value_pct_of_initial": (
                    final_value / initial_value * 100.0 if initial_value else 0.0
                ),
                "training_score_pct_of_initial": training_score_pct,
                "validation_score_pct_of_initial": validation_score_pct,
                "validation_status": validation_status,
                "validation_independent": validation_independent if validation_enabled else None,
                "training_window": training_window,
                "validation_window": validation_window,
                "initial_value": initial_value,
                "final_value_with_unrealized": final_value,
                "overall_return": account_result.get("return", 0.0),
                "overall_win_rate": account_result.get("win_rate", 0.0),
                "overall_fees": account_result.get("total_fees", 0.0),
                "return__" + account_name: account_result.get("return"),
                "win_rate__" + account_name: account_result.get("win_rate"),
                "best_params": result["best_params"],
                "best_backtest_report": artifacts.get("report_html", ""),
                "validation_final_value": validation_account_result.get("final"),
                "validation_return": validation_account_result.get("return"),
                "validation_backtest_report": (
                    validation_artifacts.get("report_html", "") if validation_artifacts else ""
                ),
            })
            overview_entries.append({
                "account": account_name,
                "method": method,
                "n_trials": result["n_trials"],
                "training_score_pct": training_score_pct,
                "validation_score_pct": validation_score_pct,
                "validation_status": validation_status,
                "training_window": training_window,
                "validation_window": validation_window,
                "best_backtest_report": Path(artifacts["report_html"]).resolve().relative_to(results_dir.resolve()).as_posix()
                if artifacts.get("report_html") else "",
                "validation_backtest_report": Path(validation_artifacts["report_html"]).resolve().relative_to(results_dir.resolve()).as_posix()
                if validation_artifacts and validation_artifacts.get("report_html") else "",
            })
            write_json(scope_dir / "best_params.json", {
                "account": account_name,
                "payment_currency": account.get("payment_currency", "KRW"),
                "objective_score_pct": result["best_value"],
                "score_label": score_label,
                "params": result["best_params"],
                "training": {
                    "score_pct_of_initial": training_score_pct,
                    "window": training_window,
                    "result": account_result,
                    "report_html": artifacts.get("report_html", ""),
                },
                "validation": {
                    "status": validation_status,
                    "independent": validation_independent if validation_enabled else None,
                    "score_pct_of_initial": validation_score_pct,
                    "window": validation_window,
                    "result": validation_account_result if validation_result is not None else None,
                    "report_html": validation_artifacts.get("report_html", "")
                    if validation_artifacts else "",
                },
            })

        walk_forward_summary = None
        walk_forward_enabled = (
            bool(args.walk_forward)
            if args.walk_forward is not None
            else bool(getattr(tuning_config, "ENABLE_WALK_FORWARD", False))
        )
        if walk_forward_enabled:
            walk_forward_summary = run_fixed_ratio_walk_forward(
                accounts=accounts_with_data,
                backtest_data=backtest_data,
                test_broker_factory=backtest_config.get_test_brokers,
                tuning_config=tuning_config,
                tuning_method=method,
                output_dir=results_dir / "walk_forward",
                training_period=tuning_config.WALK_FORWARD_TRAINING_PERIOD,
                test_period=tuning_config.WALK_FORWARD_TEST_PERIOD,
                start_time=backtest_config.start_time,
                end_time=backtest_config.end_time,
                n_trials=int(
                    args.walk_forward_trials
                    if args.walk_forward_trials is not None
                    else getattr(tuning_config, "WALK_FORWARD_TRIALS", n_trials)
                ),
                random_seed=int(getattr(tuning_config, "RANDOM_SEED", 42)),
                save_optuna_db=bool(getattr(tuning_config, "SAVE_OPTUNA_DB", False)),
                inspected_ranges=getattr(tuning_config, "INSPECTED_DATA_RANGES", ()),
            )

        impact_reports = {}
        trial_frames = {}
        for item in scope_results:
            trials_df = item.get("trials_df")
            if trials_df is not None and not trials_df.empty:
                trial_frames[item["scope"]] = trials_df
        if trial_frames:
            try:
                report_param_specs = tuning_config.get_report_param_specs(
                    [account["rebalance"]["target_weights"] for account in accounts_with_data.values()]
                )
                impact_reports = write_parameter_impact_report(
                    output_dir=results_dir,
                    trial_frames=trial_frames,
                    param_specs=report_param_specs,
                    account_labels={scope: scope.removeprefix("account:") for scope in trial_frames},
                    score_label=getattr(tuning_config, "SCORE_LABEL", "Objective score"),
                )
            except ImportError as exc:
                print(f"WARN 파라미터 분석 Excel 보고서를 생략합니다. openpyxl 설치 필요: {exc}")

        optuna_report = None
        if method == "optuna":
            studies_info = [
                {
                    "study": item["study"],
                    "study_name": item["study_name"],
                    "scope_label": item["scope"],
                    "n_trials": item["n_trials"],
                }
                for item in scope_results
                if item.get("study") is not None
            ]
            if studies_info:
                optuna_report = build_combined_optuna_report(
                    studies_info=studies_info,
                    timestamp=timestamp,
                    results_dir=results_dir,
                    filename_prefix=tuning_config.STUDY_NAME,
                    score_label=getattr(tuning_config, "SCORE_LABEL", "Objective score"),
                )
        walk_forward_report_url = ""
        if isinstance(walk_forward_summary, dict):
            report_path = walk_forward_summary.get("report_html")
            if report_path:
                walk_forward_report_url = (
                    Path(str(report_path))
                    .resolve()
                    .relative_to(results_dir.resolve())
                    .as_posix()
                )

        overview_html = results_dir / "tuning_overview.html"
        overview_html.write_text(
            build_tuning_run_overview_html(
                account_entries=overview_entries,
                created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                optuna_report_url=optuna_report.name if optuna_report else "",
                parameter_impact_url="parameter_impact.html" if impact_reports else "",
                walk_forward_report_url=walk_forward_report_url,
            ),
            encoding="utf-8",
        )
        workbook_path = results_dir / "tuning_summary.xlsx"
        try:
            write_independent_tuning_excel(
                xlsx_path=workbook_path,
                scope_results=scope_results,
                score_label=getattr(tuning_config, "SCORE_LABEL", "Objective score"),
            )
        except ImportError as exc:
            workbook_path = None
            print(f"WARN Excel 보고서를 생략합니다. openpyxl 설치 필요: {exc}")
        if optuna_report and bool(getattr(tuning_config, "AUTO_OPEN_OPTUNA_REPORT_HTML", False)):
            webbrowser.open(optuna_report.resolve().as_uri())
        if bool(getattr(
            tuning_config,
            "AUTO_OPEN_TUNING_OVERVIEW_HTML",
            getattr(tuning_config, "AUTO_OPEN_SCOPE_COMPARISON_HTML", False),
        )):
            webbrowser.open(overview_html.resolve().as_uri())
        if impact_reports and bool(getattr(tuning_config, "AUTO_OPEN_PARAMETER_IMPACT_HTML", False)):
            webbrowser.open(impact_reports["html"].resolve().as_uri())
        write_json(results_dir / "run_summary.json", {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "method": method,
            "accounts_tuned_independently": list(accounts_with_data),
            "accounts_skipped": skipped_accounts,
            "data_range": {
                "start_time": backtest_config.start_time,
                "end_time": backtest_config.end_time,
                "collect_timeframe": backtest_config.collect_timeframe,
            },
            "validation": {
                "enabled": validation_enabled,
                "split_mode": periods.get("split_mode") if periods else None,
                "tuning_period": getattr(tuning_config, "TUNING_PERIOD", None),
                "validation_period": getattr(tuning_config, "VALIDATION_PERIOD", None),
                "configured_absolute_dates": {
                    "training_start_time": getattr(tuning_config, "TRAINING_START_TIME", None),
                    "training_cutoff_time": getattr(tuning_config, "TRAINING_CUTOFF_TIME", None),
                    "validation_end_time": getattr(tuning_config, "VALIDATION_END_TIME", None),
                },
                "training_window": (
                    _format_window(periods, "training_start", "training_end_exclusive")
                    if periods else None
                ),
                "validation_window": (
                    _format_window(periods, "validation_start", "validation_end_exclusive")
                    if periods else None
                ),
                "complete": validation_complete if validation_enabled else None,
                "independent": validation_independent if validation_enabled else None,
                "inspected_ranges": getattr(tuning_config, "INSPECTED_DATA_RANGES", []),
            },
            "walk_forward": walk_forward_summary,
            "tunning_results": account_results,
            "tuning_overview_html": str(overview_html.resolve()),
            "parameter_impact_report": str(impact_reports["html"].resolve()) if impact_reports else None,
            "parameter_impact_workbook": str(impact_reports["workbook"].resolve()) if "workbook" in impact_reports else None,
            "parameter_impact_csv": str(impact_reports["impact_csv"].resolve()) if "impact_csv" in impact_reports else None,
            "parameter_pairwise_csv": str(impact_reports["pairwise_csv"].resolve()) if "pairwise_csv" in impact_reports else None,
            "workbook": str(workbook_path.resolve()) if workbook_path else None,
            "optuna_report": str(optuna_report.resolve()) if optuna_report else None,
        })
        print(f"\nTuning results: {results_dir}")
        print(f"Tuning overview: {overview_html}")
        if optuna_report:
            print(f"Optuna charts: {optuna_report}")
        if impact_reports:
            print(f"Parameter impact report: {impact_reports['html']}")
        print(f"Summary workbook: {workbook_path}")
    finally:
        for broker in all_brokers.values():
            close = getattr(broker, "close", None)
            if callable(close):
                close()


if __name__ == "__main__":
    main()


