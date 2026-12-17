"""
Walk-Forward Optimization (WFO) 백테스트

개념:
    1. 전체 데이터를 Train(튜닝) + Test(거래) 섹션으로 분할
    2. 각 Train 구간에서 하이퍼파라미터 튜닝 (Optuna)
    3. 해당 Test 구간에서 튜닝된 파라미터로 거래
    4. 창을 이동하며 반복

각 섹션은 독립 실행:
    - 섹션마다 새 test_brokers 생성 (자산 누적 X)
    - Train과 Test 구간이 명확히 분리되어 데이터 누수 방지

결과 스키마: sequential 과 동일 + "sections" 키 추가
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from .sequential_backtest import run_backtest as run_sequential
from .result_builder import calc_return_pct


# ======================================================================
# 헬퍼: 날짜/데이터 분할
# ======================================================================

def _split_date_range(
    start_time: datetime,
    end_time: datetime,
    train_days: int,
    test_days: int,
    step_days: int,
) -> List[Tuple[datetime, datetime, datetime, datetime, int]]:
    """날짜 범위를 [(train_start, train_end, test_start, test_end, idx), ...]로 분할."""
    sections = []
    section_idx = 0
    test_start = start_time + timedelta(days=train_days)

    while test_start < end_time:
        train_start = test_start - timedelta(days=train_days)
        train_end = test_start
        test_end = min(test_start + timedelta(days=test_days), end_time)

        if (test_end - test_start).total_seconds() < 3600:
            break

        sections.append((train_start, train_end, test_start, test_end, section_idx))
        test_start += timedelta(days=step_days)
        section_idx += 1

    return sections


def _slice_data_by_date(
    all_data: Dict[Any, pd.DataFrame],
    start_dt: datetime,
    end_dt: datetime,
) -> Dict[Any, pd.DataFrame]:
    """주어진 날짜 범위로 모든 DataFrame 필터링."""
    sliced = {}
    for key, df in all_data.items():
        if df.empty:
            continue
        if "Time" in df.columns:
            mask = (df["Time"] >= start_dt) & (df["Time"] <= end_dt)
            sub = df[mask]
        else:
            sub = df[(df.index >= start_dt) & (df.index <= end_dt)]
        if not sub.empty:
            sliced[key] = sub
    return sliced


def _detect_data_time_range(all_data: Dict[Any, pd.DataFrame]) -> Tuple[datetime, datetime]:
    """전체 데이터의 시작/끝 시간 추정."""
    min_time = None
    max_time = None
    for df in all_data.values():
        if df.empty:
            continue
        if "Time" in df.columns:
            t_col = df["Time"]
        else:
            t_col = df.index
        if not pd.api.types.is_datetime64_any_dtype(t_col):
            continue
        cur_min = t_col.min()
        cur_max = t_col.max()
        min_time = cur_min if min_time is None else min(min_time, cur_min)
        max_time = cur_max if max_time is None else max(max_time, cur_max)

    if min_time is None or max_time is None:
        raise ValueError("데이터에서 시간 정보를 찾을 수 없습니다.")

    return pd.Timestamp(min_time).to_pydatetime(), pd.Timestamp(max_time).to_pydatetime()


# ======================================================================
# 헬퍼: Optuna 튜닝
# ======================================================================

def _optimize_params_for_section(
    *,
    train_data: Dict[Any, pd.DataFrame],
    test_broker_factory: Callable,
    tuning_config: Any,
    strategy_factory: Callable,
    accounts: Dict[str, Any],
    section_idx: int,
    n_trials: int,
    take_profit: float,
    stop_loss: float,
) -> Tuple[Dict[str, Any], float]:
    """한 train 구간에 대해 Optuna 최적화 -> (best_params, best_score)."""
    import optuna

    study = optuna.create_study(direction="maximize", study_name=f"wfo_section_{section_idx}")

    def objective(trial):
        params = tuning_config.get_optuna_params(trial)
        if hasattr(tuning_config, "check_constraints") and not tuning_config.check_constraints(params):
            raise optuna.exceptions.TrialPruned()

        try:
            section_brokers = test_broker_factory()
            tp = float(params.get("take_profit_percent", take_profit))
            sl = -abs(float(params.get("stop_loss_percent", abs(stop_loss))))

            result = run_sequential(
                all_data=train_data,
                strategy_params=params,
                strategy_factory=strategy_factory,
                accounts=accounts,
                test_brokers=section_brokers,
                verbose=False,
                take_profit=tp,
                stop_loss=sl,
            )

            return tuning_config.calculate_objective(
                result["total_final_with_unrealized"],
                result["total_init"],
            )
        except Exception:
            raise optuna.exceptions.TrialPruned()

    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    completed = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    if not completed:
        raise RuntimeError(f"섹션 {section_idx}에서 완료된 trial이 없습니다.")

    return study.best_params, study.best_value


# ======================================================================
# 헬퍼: 섹션 결과 합치기
# ======================================================================

def _empty_merged_result(accounts: Dict[str, Any]) -> Dict[str, Any]:
    """섹션이 0개일 때의 빈 결과."""
    return {
        "total_init": sum(acc["budget"] for acc in accounts.values()),
        "total_final": 0,
        "total_unrealized": 0,
        "total_final_with_unrealized": 0,
        "total_return": 0,
        "mixed_currency": False,
        "total_fees": 0,
        "open_positions": 0,
        "per_account": {},
        "by_currency": {
            "total_init": {},
            "total_final": {},
            "total_unrealized": {},
            "total_final_with_unrealized": {},
            "total_return": {},
        },
        "trades": [],
        "portfolio_history": [],
        "win_rate": 0,
        "avg_profit": 0,
        "window_size": 0,
    }


def _merge_section_results(
    accounts: Dict[str, Any],
    section_test_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """섹션별 sequential 결과를 sequential 표준 스키마로 합치기.

    각 섹션은 독립 자본으로 시뮬레이션되므로:
        - 계좌 cumulative_pnl = sum(섹션별 (final - initial))
        - final = budget + cumulative_pnl
        - 통계는 trades에서 직접 계산해 일관성 유지
    """
    if not section_test_results:
        return _empty_merged_result(accounts)

    all_trades: List[Dict[str, Any]] = []
    all_portfolio: List[Dict[str, Any]] = []
    for sec in section_test_results:
        all_trades.extend(sec.get("trades", []))
        all_portfolio.extend(sec.get("portfolio_history", []))

    sells = [t for t in all_trades if t.get("action") == "SELL"]
    wins = [t for t in sells if t.get("profit_rate", 0) > 0]
    win_rate = (len(wins) / len(sells) * 100) if sells else 0
    avg_profit = (sum(t.get("profit_rate", 0) for t in sells) / len(sells)) if sells else 0
    total_fees = sum(t.get("fee", 0) for t in all_trades)

    per_account: Dict[str, Any] = {}
    for acc_name, acc in accounts.items():
        ccy = acc.get("payment_currency", "KRW")
        budget = float(acc.get("budget", 0))

        cumulative_pnl = 0.0
        last_open_positions = 0
        last_unrealized = 0.0

        for sec in section_test_results:
            acc_result = sec.get("per_account", {}).get(acc_name, {})
            if not acc_result:
                continue
            sec_initial = float(acc_result.get("initial", budget))
            sec_final = float(acc_result.get("final", sec_initial))
            cumulative_pnl += (sec_final - sec_initial)
            last_open_positions = int(acc_result.get("open_positions", 0))
            last_unrealized = float(acc_result.get("unrealized", 0))

        acc_trades_list = [t for t in all_trades if t.get("account") == acc_name]
        acc_sells_list = [t for t in acc_trades_list if t.get("action") == "SELL"]
        acc_wins_list = [t for t in acc_sells_list if t.get("profit_rate", 0) > 0]
        acc_win_rate = (len(acc_wins_list) / len(acc_sells_list) * 100) if acc_sells_list else 0
        acc_avg_profit = (sum(t.get("profit_rate", 0) for t in acc_sells_list) / len(acc_sells_list)) if acc_sells_list else 0

        final = budget + cumulative_pnl

        per_account[acc_name] = {
            "market": acc.get("market", ""),
            "payment_currency": ccy,
            "max_holdings": acc.get("max_holdings", None),
            "buy_watch_tickers": acc.get("buy_watch_tickers", []),
            "sell_watch_tickers": acc.get("sell_watch_tickers") or acc.get("buy_watch_tickers", []),
            "initial": budget,
            "final_cash": final - last_unrealized,
            "unrealized": last_unrealized,
            "final": final,
            "return": calc_return_pct(budget, final),
            "trades": len(acc_trades_list),
            "win_rate": acc_win_rate,
            "avg_profit": acc_avg_profit,
            "total_fees": sum(t.get("fee", 0) for t in acc_trades_list),
            "open_positions": last_open_positions,
        }

    init_by_currency: Dict[str, float] = {}
    final_by_currency: Dict[str, float] = {}
    unrealized_by_currency: Dict[str, float] = {}
    for acc_name, ar in per_account.items():
        ccy = ar["payment_currency"]
        init_by_currency[ccy] = init_by_currency.get(ccy, 0.0) + float(ar["initial"])
        final_by_currency[ccy] = final_by_currency.get(ccy, 0.0) + float(ar["final_cash"])
        unrealized_by_currency[ccy] = unrealized_by_currency.get(ccy, 0.0) + float(ar["unrealized"])

    final_with_unrealized_by_currency = {
        ccy: final_by_currency.get(ccy, 0.0) + unrealized_by_currency.get(ccy, 0.0)
        for ccy in init_by_currency.keys()
    }
    return_by_currency = {
        ccy: calc_return_pct(init_by_currency.get(ccy, 0.0), final_with_unrealized_by_currency.get(ccy, 0.0))
        for ccy in init_by_currency.keys()
    }

    total_init = sum(init_by_currency.values())
    total_final = sum(final_by_currency.values())
    total_unrealized = sum(unrealized_by_currency.values())
    total_final_with_unrealized = total_final + total_unrealized

    window_size = section_test_results[-1].get("window_size", 0) if section_test_results else 0

    return {
        "total_init": total_init,
        "total_final": total_final,
        "total_unrealized": total_unrealized,
        "total_final_with_unrealized": total_final_with_unrealized,
        "total_return": calc_return_pct(total_init, total_final_with_unrealized),
        "mixed_currency": len(init_by_currency) > 1,
        "total_fees": total_fees,
        "open_positions": sum(ar["open_positions"] for ar in per_account.values()),
        "per_account": per_account,
        "by_currency": {
            "total_init": init_by_currency,
            "total_final": final_by_currency,
            "total_unrealized": unrealized_by_currency,
            "total_final_with_unrealized": final_with_unrealized_by_currency,
            "total_return": return_by_currency,
        },
        "trades": all_trades,
        "portfolio_history": all_portfolio,
        "win_rate": win_rate,
        "avg_profit": avg_profit,
        "window_size": window_size,
    }


# ======================================================================
# 메인 엔진
# ======================================================================

def run_walk_forward_backtest(
    all_data: Dict[Any, pd.DataFrame],
    strategy_params: Dict[str, Any],  # 사용 안함 (호환용)
    strategy_factory: type,
    accounts: Dict[str, Any],
    test_brokers: Optional[Dict[str, Any]] = None,
    test_broker_factory: Optional[Callable] = None,
    verbose: bool = False,
    take_profit: float = 5.0,
    stop_loss: float = -3.0,
    window_size: Optional[int] = None,
    # WFO 전용
    wfo_config: Optional[Dict[str, Any]] = None,
    tuning_config: Any = None,
    backtest_config: Any = None,
) -> Dict[str, Any]:
    """Walk-Forward Optimization 백테스트.

    Args:
        all_data: {(market, ticker): DataFrame}
        strategy_params: 무시 (WFO는 매 섹션 새로 튜닝)
        strategy_factory: 전략 클래스
        accounts: 계좌 설정
        test_brokers: 무시 (섹션마다 새 broker)
        test_broker_factory: 섹션마다 호출할 broker 생성 함수 (필수)
        verbose: 진행 로그
        take_profit, stop_loss: 거래 단계 기본값 (튜닝된 값으로 덮어씀)
        wfo_config: dict
            train_window_days, test_window_days, step_days, wfo_trials
        tuning_config: get_optuna_params/check_constraints/calculate_objective 보유 모듈
        backtest_config: 사용 안함 (호환용)

    Returns:
        sequential 호환 스키마 + "sections" 키
    """
    if test_broker_factory is None:
        raise ValueError("WFO는 test_broker_factory가 필수입니다 (섹션마다 새 broker 생성).")
    if tuning_config is None:
        raise ValueError("WFO는 tuning_config가 필수입니다 (Optuna 파라미터 샘플링).")

    cfg = wfo_config or {}
    train_days = int(cfg.get("train_window_days", 7))
    test_days = int(cfg.get("test_window_days", 1))
    step_days = int(cfg.get("step_days", 1))
    n_trials = int(cfg.get("wfo_trials", 20))

    min_t, max_t = _detect_data_time_range(all_data)

    print("WFO 백테스트")
    print(f"  전체 기간: {min_t} ~ {max_t}")
    print(f"  Train {train_days}일 + Test {test_days}일, Step {step_days}일, Trial/Section {n_trials}회")

    sections = _split_date_range(min_t, max_t, train_days, test_days, step_days)
    print(f"  분할된 섹션: {len(sections)}개")

    if not sections:
        raise ValueError("WFO 섹션을 만들 수 없습니다. 기간이 train_days 보다 짧습니다.")

    section_records: List[Dict[str, Any]] = []
    section_test_results: List[Dict[str, Any]] = []

    print("=" * 80)
    print("섹션별 튜닝 + 거래 시작")
    print("=" * 80)

    for train_start, train_end, test_start, test_end, sec_idx in sections:
        print(f"\n[섹션 {sec_idx}]  Train: {train_start.date()} ~ {train_end.date()}  |  Test: {test_start.date()} ~ {test_end.date()}")

        train_data = _slice_data_by_date(all_data, train_start, train_end)
        test_data = _slice_data_by_date(all_data, test_start, test_end)

        if not train_data:
            print("  WARN Train 데이터 없음, 스킵")
            continue
        if not test_data:
            print("  WARN Test 데이터 없음, 스킵")
            continue

        try:
            best_params, best_score = _optimize_params_for_section(
                train_data=train_data,
                test_broker_factory=test_broker_factory,
                tuning_config=tuning_config,
                strategy_factory=strategy_factory,
                accounts=accounts,
                section_idx=sec_idx,
                n_trials=n_trials,
                take_profit=take_profit,
                stop_loss=stop_loss,
            )
            print(f"  OK 튜닝 완료 (점수: {best_score:.2f}%)")
        except Exception as e:
            print(f"  FAIL 튜닝 실패: {e}")
            continue

        try:
            section_brokers = test_broker_factory()
            tp = float(best_params.get("take_profit_percent", take_profit))
            sl = -abs(float(best_params.get("stop_loss_percent", abs(stop_loss))))

            sec_result = run_sequential(
                all_data=test_data,
                strategy_params=best_params,
                strategy_factory=strategy_factory,
                accounts=accounts,
                test_brokers=section_brokers,
                verbose=False,
                take_profit=tp,
                stop_loss=sl,
                window_size=window_size,
            )
            print(
                f"  OK 거래: {sec_result['total_init']:,.0f} -> "
                f"{sec_result['total_final_with_unrealized']:,.0f}  "
                f"({sec_result['total_return']:+.2f}%, 거래 {len(sec_result['trades'])}건)"
            )

            section_test_results.append(sec_result)
            section_records.append({
                "section_idx": sec_idx,
                "train_start": train_start,
                "train_end": train_end,
                "test_start": test_start,
                "test_end": test_end,
                "best_params": best_params,
                "best_score": best_score,
                "test_result": sec_result,
            })
        except Exception as e:
            print(f"  FAIL 거래 실패: {e}")
            continue

    print("\n" + "=" * 80)
    print(f"WFO 완료: 섹션 {len(section_records)}/{len(sections)}개 성공")
    print("=" * 80)

    merged = _merge_section_results(accounts, section_test_results)
    merged["sections"] = section_records
    merged["is_walk_forward"] = True
    return merged
