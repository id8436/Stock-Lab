"""Fixed-ratio walk-forward optimization using the shared tuning engine."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timedelta
from html import escape
import json
from pathlib import Path
import statistics
import sys
from types import MethodType, SimpleNamespace
from typing import Any, Mapping, cast

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CURRENT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from j3_infrastructure.back_test_method import save_backtest_artifacts
from j3_infrastructure import UnifiedDBClient, TestBroker
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j0_config.infrastructure.runtime_config import get_account_config
from j3_infrastructure.tuning import (
    load_module_from_path,
    resolve_tuning_method,
    run_tuning_once,
    safe_name,
    write_json,
)
from j3_infrastructure import (
    build_walk_forward_windows,
    inspect_data_coverage,
    overlaps_previously_inspected_period,
    slice_backtest_data,
    validation_window_is_complete,
)
from j4_do_strategies.rebalancing_fixed.config_runtime import TUNING_RESULTS_DIR

WFO_PARAMETER_SELECTION_POLICY = (
    "각 구간의 파라미터는 해당 훈련 구간만으로 선택합니다. "
    "테스트 점수는 강건성 평가용이며 최종 파라미터 선택에 사용하지 않습니다."
)


def _window_info(start: pd.Timestamp, end_exclusive: pd.Timestamp) -> dict[str, str]:
    start_datetime = pd.Timestamp(start).to_pydatetime()
    end_datetime = pd.Timestamp(end_exclusive).to_pydatetime()
    if not isinstance(start_datetime, datetime) or not isinstance(end_datetime, datetime):
        raise ValueError("walk-forward window timestamps must be valid datetimes")
    return {
        "start_time": start_datetime.isoformat(sep=" "),
        "end_time_exclusive": end_datetime.isoformat(sep=" "),
        "end_time_inclusive": (end_datetime - timedelta(seconds=1)).isoformat(sep=" "),
    }


def _price_snapshot(data: Mapping[Any, pd.DataFrame], account: Mapping[str, Any]) -> dict:
    prices = {}
    market = account["market"]
    for ticker in account.get("rebalance", {}).get("target_weights", {}):
        frame = data.get((market, ticker))
        if frame is None or frame.empty:
            continue
        prices[(market, ticker)] = float(frame.iloc[-1]["Close"])
    return prices


def _account_end_value(result: Mapping[str, Any], account_name: str) -> float:
    account_result = result.get("per_account", {}).get(account_name)
    if not account_result or account_result.get("final") is None:
        raise ValueError(f"walk-forward 결과에 계좌 평가액이 없습니다: {account_name}")
    return float(account_result["final"])


def _summarize_account_results(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    account_names = dict.fromkeys(str(record.get("account", "")) for record in records)
    summaries = {}
    for account_name in account_names:
        sections = [record for record in records if record.get("account") == account_name]
        completed = [
            record for record in sections
            if str(record.get("status", "")).startswith("completed")
            and record.get("test_score_pct") is not None
        ]
        scores = [float(record["test_score_pct"]) for record in completed]
        independent_scores = [
            float(record["test_score_pct"])
            for record in completed
            if record.get("status") == "completed_independent"
        ]

        def compounded_score(values: list[float]) -> float | None:
            if not values:
                return None
            total = 100.0
            for value in values:
                total *= value / 100.0
            return total

        total_compounded_score = compounded_score(scores)
        independent_compounded_score = compounded_score(independent_scores)
        summaries[account_name] = {
            "total_sections": len(sections),
            "completed_sections": len(completed),
            "independent_completed_sections": sum(
                record.get("status") == "completed_independent" for record in completed
            ),
            "non_independent_completed_sections": sum(
                record.get("status") == "completed_non_independent" for record in completed
            ),
            "mean_test_score_pct": statistics.fmean(scores) if scores else None,
            "median_test_score_pct": statistics.median(scores) if scores else None,
            "test_score_std_pct": statistics.stdev(scores) if len(scores) > 1 else None,
            "mean_independent_test_score_pct": (
                statistics.fmean(independent_scores) if independent_scores else None
            ),
            "independent_test_score_std_pct": (
                statistics.stdev(independent_scores) if len(independent_scores) > 1 else None
            ),
            "compounded_test_score_pct": total_compounded_score,
            "compounded_test_return_pct": (
                total_compounded_score - 100.0 if total_compounded_score is not None else None
            ),
        }
    return summaries


def _write_walk_forward_report(
    path: Path,
    records: list[dict],
    *,
    account_summary: Mapping[str, Mapping[str, Any]],
    created_at: str,
) -> None:
    rows = []
    for record in records:
        training_score = record.get("training_score_pct")
        test_score = record.get("test_score_pct")
        training_text = f"{training_score:.2f}%" if training_score is not None else "-"
        test_text = f"{test_score:.2f}%" if test_score is not None else "-"
        training = record.get("training_window") or {}
        test = record.get("test_window") or {}
        report = record.get("test_report", "")
        report_link = (
            f'<a href="{escape(report, quote=True)}">테스트 백테스트</a>' if report else "-"
        )
        status_labels = {
            "completed_independent": "완료 (독립)",
            "completed_non_independent": "완료 (비독립)",
            "pending_future": "기간 종료 대기",
            "skipped_data": "데이터 부족",
            "tuning_failed": "튜닝 실패",
            "test_failed": "테스트 실패",
        }
        status = status_labels.get(record.get("status", ""), record.get("status", "-"))
        params = json.dumps(
            record.get("best_params") or {},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            default=str,
        )
        params_html = f"<pre>{escape(params)}</pre>" if record.get("best_params") else "-"
        rows.append(
            "<tr>"
            f"<td>{escape(str(record.get('account', '')))}</td>"
            f"<td>{int(record.get('section_idx', -1)) + 1}</td>"
            f"<td>{escape(training.get('start_time', ''))} &ndash; "
            f"{escape(training.get('end_time_inclusive', ''))}</td>"
            f"<td>{escape(test.get('start_time', ''))} &ndash; "
            f"{escape(test.get('end_time_inclusive', ''))}</td>"
            f"<td>{training_text}</td><td>{test_text}</td>"
            f"<td>{params_html}</td><td>{escape(status)}</td><td>{report_link}</td>"
            "</tr>"
        )

    summary_rows = []
    for account_name, summary in account_summary.items():
        mean_score = summary.get("mean_test_score_pct")
        deviation = summary.get("test_score_std_pct")
        cumulative_score = summary.get("compounded_test_score_pct")
        independent_mean_score = summary.get("mean_independent_test_score_pct")
        format_score = lambda score: f"{score:.2f}%" if score is not None else "-"
        summary_rows.append(
            "<tr>"
            f"<td>{escape(str(account_name))}</td>"
            f"<td>{summary.get('completed_sections', 0)} / {summary.get('total_sections', 0)}</td>"
            f"<td>{summary.get('independent_completed_sections', 0)}</td>"
            f"<td>{format_score(mean_score)}</td>"
            f"<td>{format_score(independent_mean_score)}</td>"
            f"<td>{format_score(deviation)}</td>"
            f"<td>{format_score(cumulative_score)}</td>"
            "</tr>"
        )

    path.write_text(
        "<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
        "<title>Walk-forward tuning results</title><style>"
        "body{font-family:Segoe UI,Arial,sans-serif;background:#111827;color:#e5e7eb;"
        "margin:24px}.subtle{color:#9ca3af}table{border-collapse:collapse;width:100%;font-size:13px}"
        "th,td{padding:9px;border-bottom:1px solid #374151;text-align:left;vertical-align:top}"
        "pre{white-space:pre-wrap;margin:0;max-width:360px;color:#d1d5db}"
        "th{background:#1f2937}a{color:#93c5fd}"
        "</style></head><body><h1>Walk-forward 테스트 결과</h1>"
        f"<p class='subtle'>생성 시각: {escape(created_at)}. 각 테스트 구간은 앞선 구간 종료 시점의 "
        "현금·보유 종목을 이어받습니다. 튜닝 점수와 테스트 점수는 서로 다른 기간의 값입니다. "
        f"{escape(WFO_PARAMETER_SELECTION_POLICY)}</p>"
        "<h2>계좌별 테스트 요약</h2><p class='subtle'>구간 평균·표준편차는 설명용이며, "
        "테스트 성과 순위로 파라미터를 선택하지 않습니다. 누적값은 완료 구간을 복리 연결하며, "
        "독립 구간의 평균은 독립으로 표시된 구간만 대상으로 합니다.</p>"
        f"<table><thead><tr><th>계좌</th><th>완료 구간</th><th>독립 완료 구간</th>"
        f"<th>전체 구간 평균 평가액 / 초기자산</th><th>독립 구간 평균 평가액 / 초기자산</th>"
        f"<th>전체 구간 표준편차</th>"
        f"<th>누적 테스트 평가액 / 최초 테스트 초기자산</th>"
        f"</tr></thead><tbody>{''.join(summary_rows)}</tbody></table>"
        "<h2>구간별 결과와 훈련 선택 파라미터</h2>"
        "<table><thead><tr><th>계좌</th><th>구간</th><th>훈련 기간</th><th>테스트 기간</th>"
        "<th>훈련 평가액 / 초기자산</th><th>테스트 평가액 / 구간 초기자산</th>"
        f"<th>훈련 구간에서 선택된 파라미터</th><th>독립성/상태</th>"
        f"<th>테스트 보고서</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
        "</body></html>",
        encoding="utf-8",
    )


def run_fixed_ratio_walk_forward(
    *,
    accounts: Mapping[str, Mapping[str, Any]],
    backtest_data: Mapping[Any, pd.DataFrame],
    test_broker_factory,
    tuning_config: Any,
    tuning_method: str,
    output_dir: Path,
    training_period: Mapping[str, Any],
    test_period: Mapping[str, Any],
    start_time: Any,
    end_time: Any,
    n_trials: int,
    random_seed: int = 42,
    save_optuna_db: bool = False,
    inspected_ranges=(),
    now: Any = None,
) -> dict[str, Any]:
    """Tune each rolling training window and trade adjacent test windows.

    The same test brokers are retained across sections. After the first section,
    the executor is told not to reset them, and its rebalance timestamp / average
    cost state is passed forward. Every training trial is still independently
    reset by the normal fixed-ratio executor.
    """
    periods = build_walk_forward_windows(
        start_time=start_time,
        end_time=end_time,
        training_period=training_period,
        test_period=test_period,
    )
    if not periods:
        raise ValueError(
            "워크 포워드 구간이 없습니다. 전체 데이터 기간을 훈련 기간 + 테스트 기간보다 길게 설정하세요."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for account_index, (account_name, account) in enumerate(accounts.items(), start=1):
        account_key = (
            f"{account_index:02d}_{safe_name(account['market'])}_"
            f"{safe_name(account.get('payment_currency', 'currency'))}"
        )
        scoped_config = SimpleNamespace(accounts={account_name: deepcopy(account)})
        persistent_brokers = test_broker_factory()
        if account_name not in persistent_brokers:
            raise ValueError(f"WFO용 TestBroker를 생성하지 못했습니다: {account_name}")
        scoped_persistent_brokers = {account_name: persistent_brokers[account_name]}
        account_state = None
        carried_values = None
        carried_prices = None
        sections_dir = output_dir / account_key

        for window in periods:
            section_idx = int(window["section_idx"])
            training_window = _window_info(
                window["training_start"], window["training_end_exclusive"]
            )
            test_window = _window_info(window["test_start"], window["test_end_exclusive"])
            record: dict[str, Any] = {
                "account": account_name,
                "section_idx": section_idx,
                "training_window": training_window,
                "test_window": test_window,
                "training_score_pct": None,
                "test_score_pct": None,
                "independent": None,
                "best_params": None,
                "test_report": "",
            }
            if not validation_window_is_complete(window["test_end_exclusive"], now=now):
                record["status"] = "pending_future"
                records.append(record)
                break

            training_data = slice_backtest_data(
                backtest_data,
                start_time=window["training_start"],
                end_time_exclusive=window["training_end_exclusive"],
            )
            test_data = slice_backtest_data(
                backtest_data,
                start_time=window["test_start"],
                end_time_exclusive=window["test_end_exclusive"],
            )
            ticker_symbols = list(account.get("rebalance", {}).get("target_weights", {}))
            if any(
                not training_data.get((account["market"], ticker), pd.DataFrame()).size
                for ticker in ticker_symbols
            ) or any(
                not test_data.get((account["market"], ticker), pd.DataFrame()).size
                for ticker in ticker_symbols
            ):
                record["status"] = "skipped_data"
                records.append(record)
                break

            record["independent"] = not overlaps_previously_inspected_period(
                window["test_start"], window["test_end_exclusive"], inspected_ranges
            )
            tuning_config.configure_account_tuning(account["rebalance"]["target_weights"])
            section_dir = sections_dir / f"section_{section_idx + 1:03d}"
            section_dir.mkdir(parents=True, exist_ok=True)
            training_results_dir = section_dir / "training_tuning"
            training_results_dir.mkdir(parents=True, exist_ok=True)
            study_name = f"{tuning_config.STUDY_NAME}__wfo_{account_key}_{section_idx + 1:03d}"
            tuning_brokers = test_broker_factory()
            scoped_tuning_brokers = {account_name: tuning_brokers[account_name]}
            try:
                tuning_result = run_tuning_once(
                    scope_label=f"walk-forward:{account_name}:section:{section_idx + 1}",
                    scoped_study_name=study_name,
                    scoped_backtest_config=scoped_config,
                    n_trials=int(n_trials),
                    random_seed=int(random_seed) + section_idx,
                    tuning_method=tuning_method,
                    results_dir=training_results_dir,
                    backtest_data=training_data,
                    test_brokers=scoped_tuning_brokers,
                    save_optuna_db=save_optuna_db,
                    tuning_config=tuning_config,
                    fused_strategy_class=object,
                )
                best_params = tuning_config.decode_tuned_params(
                    tuning_result["best_params"],
                    tickers=list(account["rebalance"]["target_weights"]),
                )
                training_result = tuning_config.execute_backtest(
                    params=best_params,
                    backtest_data=training_data,
                    test_brokers=scoped_tuning_brokers,
                    backtest_config=scoped_config,
                    verbose=False,
                )
                training_score = tuning_config.calculate_objective_from_result(training_result)
                record["training_score_pct"] = float(training_score)
                record["best_params"] = best_params
            except Exception as exc:
                record["status"] = "tuning_failed"
                record["error"] = str(exc)
                records.append(record)
                break

            try:
                test_result = tuning_config.execute_backtest(
                    params=best_params,
                    backtest_data=test_data,
                    test_brokers=scoped_persistent_brokers,
                    backtest_config=scoped_config,
                    verbose=False,
                    reset_brokers=account_state is None,
                    initial_state=account_state,
                    initial_values=carried_values,
                    initial_prices=carried_prices,
                )
            except Exception as exc:
                record["status"] = "test_failed"
                record["error"] = str(exc)
                records.append(record)
                break

            account_test_result = test_result.get("per_account", {}).get(account_name, {})
            section_initial = float(account_test_result.get("initial", 0.0))
            test_score = (
                float(account_test_result.get("final", 0.0)) / section_initial * 100.0
                if section_initial else 0.0
            )
            account_state = test_result.pop("_engine_state", None)
            if account_state is None:
                raise RuntimeError("고정비율 실행기가 WFO 상태를 반환하지 않았습니다.")
            carried_values = {account_name: _account_end_value(test_result, account_name)}
            carried_prices = _price_snapshot(test_data, account)

            artifacts = save_backtest_artifacts(
                all_data=test_data,
                result=test_result,
                output_root=section_dir / "test_backtest_reports",
                auto_open=False,
            )
            test_report = Path(artifacts["report_html"]).resolve().relative_to(output_dir.resolve()).as_posix()
            record.update({
                "status": "completed_independent" if record["independent"] else "completed_non_independent",
                "test_score_pct": float(test_score),
                "test_report": test_report,
                "test_final_value": account_test_result.get("final"),
                "test_initial_value": section_initial,
            })
            write_json(section_dir / "walk_forward_section.json", record)
            records.append(record)

    account_summary = _summarize_account_results(records)
    report_path = output_dir / "walk_forward_overview.html"
    _write_walk_forward_report(
        report_path,
        records,
        account_summary=account_summary,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    summary = {
        "training_period": dict(training_period),
        "test_period": dict(test_period),
        "sections": records,
        "account_summary": account_summary,
        "parameter_selection_policy": WFO_PARAMETER_SELECTION_POLICY,
        "final_parameters_selected": False,
        "report_html": str(report_path.resolve()),
        "summary_json": str((output_dir / "walk_forward_summary.json").resolve()),
        "state_policy": "carry_cash_holdings_rebalance_time_and_average_cost_across_test_windows",
    }
    write_json(output_dir / "walk_forward_summary.json", summary)
    return summary


def _load_backtest_config() -> SimpleNamespace:
    backtest_module = load_module_from_path(
        "rebalancing_fixed_wfo_backtest_config", CURRENT_DIR / "step01_config.py"
    )
    # The shared collector imports step01_config using its script-local module name.
    sys.modules["step01_config"] = backtest_module
    collector_module = load_module_from_path(
        "rebalancing_fixed_wfo_collector", CURRENT_DIR / "step02_collect_data.py"
    )
    return SimpleNamespace(
        accounts=backtest_module.accounts,
        start_time=backtest_module.start_time,
        end_time=backtest_module.end_time,
        collect_timeframe=backtest_module.collect_timeframe,
        get_test_brokers=backtest_module.get_test_brokers,
        get_db_config=collector_module.get_db_config,
    )


def _build_offline_test_brokers(accounts: Mapping[str, Mapping[str, Any]]) -> dict[str, TestBroker]:
    """Create TestBrokers from configured trading rules without constructing API clients."""
    test_brokers = {}
    account_rule_names = {
        "KISBroker": ("commission_rate", "flat_fee", "minimum_fee", "minimum_order"),
        "KISOverseasBroker": ("commission_rate",),
        "BithumbBroker": ("commission_rate", "flat_fee", "minimum_fee", "minimum_order"),
    }

    for account_name, account in accounts.items():
        broker_type = account.get("broker")
        if not isinstance(broker_type, type) or not issubclass(broker_type, BrokerBase):
            raise TypeError(f"{account_name}: offline WFO requires a broker class in account config")
        broker_class = cast(type[BrokerBase], broker_type)
        if broker_class.__name__ not in account_rule_names:
            raise TypeError(f"{account_name}: no offline trading-rule mapping for {broker_class.__name__}")

        source_broker: BrokerBase = object.__new__(broker_class)
        account_id = account.get("account_id")
        account_config = (
            get_account_config(account_id)
            if account_id and not str(account_id).startswith("REPLACE_") else {}
        )
        account_fees = account_config.get("fees", {})
        account_fees = {**account_fees, **account.get("fees", {})}
        configured_rules = {
            name: account_fees.get(name, 0.0025 if name == "commission_rate" else 0.0)
            for name in account_rule_names[broker_class.__name__]
        }
        BrokerBase.__init__(
            source_broker,
            commission_rate=float(configured_rules.get("commission_rate", 0.0025)),
            flat_fee=float(configured_rules.get("flat_fee", 0.0)),
            minimum_fee=float(configured_rules.get("minimum_fee", 0.0)),
            minimum_order=float(configured_rules.get("minimum_order", 0.0)),
            price_unit_rules=getattr(broker_class, "_DEFAULT_PRICE_UNIT_RULES", None),
            coin_unit_rules=getattr(broker_class, "_DEFAULT_COIN_UNIT_RULES", None),
        )
        source_broker.get_trading_rules = MethodType(BrokerBase.get_trading_rules, source_broker)
        test_brokers[account_name] = TestBroker(
            source_broker=source_broker,
            budget=float(account["budget"]),
            payment_currency=account.get("payment_currency", "KRW"),
        )
    return test_brokers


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
    parser = argparse.ArgumentParser(
        description="Run fixed-ratio walk-forward optimization on already-collected local data."
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=None,
        help="Override WALK_FORWARD_TRIALS for a controlled smoke run.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: a timestamped folder under this tuning examples).",
    )
    parser.add_argument(
        "--database-path",
        type=Path,
        default=None,
        help="Optional SQLite file override (useful for isolated local smoke tests).",
    )
    args = parser.parse_args()
    if args.trials is not None and args.trials <= 0:
        parser.error("--trials must be greater than zero")

    tuning_config = load_module_from_path(
        "rebalancing_fixed_wfo_tuning_config", CURRENT_DIR / "step07_tunning_config.py"
    )
    backtest_config = _load_backtest_config()
    db_config = backtest_config.get_db_config()
    if args.database_path is not None:
        if db_config.get("type") != "sqlite":
            parser.error("--database-path is supported only with SQLite configuration")
        db_config = {
            "type": "sqlite",
            "config": {"database_path": str(args.database_path.resolve())},
        }
    if db_config.get("type") == "sqlite":
        database_path = Path(db_config.get("config", {}).get("database_path", ""))
        if not database_path.is_file():
            raise SystemExit(
                f"로컬 백테스트 데이터베이스가 없습니다: {database_path}. "
                "외부 수집은 자동 실행하지 않았습니다. 이 전략의 step02_collect_data.py를 먼저 실행하세요."
            )
    database = UnifiedDBClient(lambda: db_config)
    try:
        backtest_data = database.load_backtest_data(
            accounts=backtest_config.accounts,
            start_time=backtest_config.start_time,
            end_time=backtest_config.end_time,
            verbose=True,
            timeframe=backtest_config.collect_timeframe,
        )
    finally:
        database.close()

    if not backtest_data:
        raise SystemExit(
            "요청 기간의 로컬 데이터가 없습니다. 외부 수집을 자동 실행하지 않았습니다. "
            "이 전략의 step02_collect_data.py를 실행한 뒤 다시 시도하세요."
        )
    typed_backtest_data = cast(
        Mapping[tuple[str, str], pd.DataFrame], cast(object, backtest_data)
    )
    coverage_issues = inspect_data_coverage(
        accounts=backtest_config.accounts,
        backtest_data=typed_backtest_data,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        timeframe=backtest_config.collect_timeframe,
    )
    if coverage_issues:
        details = "\n".join(
            f"- {issue['market']}/{issue['ticker']}: {issue['reason']}"
            for issue in coverage_issues
        )
        raise SystemExit(
            "WFO를 중단했습니다. 자동 수집은 수행하지 않았으며, 데이터 coverage를 먼저 보완하세요.\n"
            f"{details}"
        )

    trials = int(
        args.trials
        if args.trials is not None
        else getattr(tuning_config, "WALK_FORWARD_TRIALS", tuning_config.N_TRIALS)
    )
    output_dir = args.output_dir or (
        TUNING_RESULTS_DIR
        / f"{tuning_config.STUDY_NAME}_walk_forward_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    )
    output_dir = output_dir.resolve()
    summary = run_fixed_ratio_walk_forward(
        accounts=backtest_config.accounts,
        backtest_data=typed_backtest_data,
        test_broker_factory=lambda: _build_offline_test_brokers(backtest_config.accounts),
        tuning_config=tuning_config,
        tuning_method=resolve_tuning_method(tuning_config),
        output_dir=output_dir,
        training_period=tuning_config.WALK_FORWARD_TRAINING_PERIOD,
        test_period=tuning_config.WALK_FORWARD_TEST_PERIOD,
        start_time=backtest_config.start_time,
        end_time=backtest_config.end_time,
        n_trials=trials,
        random_seed=int(getattr(tuning_config, "RANDOM_SEED", 42)),
        save_optuna_db=bool(getattr(tuning_config, "SAVE_OPTUNA_DB", False)),
        inspected_ranges=getattr(tuning_config, "INSPECTED_DATA_RANGES", ()),
    )
    print(f"\nWalk-forward HTML report: {summary['report_html']}")
    print(f"Walk-forward JSON summary: {summary['summary_json']}")


if __name__ == "__main__":
    main()






