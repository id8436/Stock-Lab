"""계좌별 목표 비중을 유지하는 포트폴리오 리밸런싱 백테스트."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Tuple

from j2_strategies.rebalancing_strategy import RebalanceAction, ThresholdRebalancingStrategy
from j2_strategies.rebalancing_strategy.fixed_ratio_rebalancing import FixedRatioRebalancingStrategy

from .result_builder import build_empty_result, build_final_result


def _scalar(value):
    return value.iloc[0] if hasattr(value, "iloc") else value


def _latest_prices(
    all_data: Mapping[Tuple[str, str], Any],
    market: str,
    tickers: List[str],
    ts,
    fallback_prices: Optional[Mapping[Tuple[str, str], float]] = None,
) -> Dict[str, float]:
    prices: Dict[str, float] = {}
    for ticker in tickers:
        df = all_data.get((market, ticker))
        if df is None or df.empty:
            continue
        available = df[df.index <= ts]
        if available.empty:
            fallback = (fallback_prices or {}).get((market, ticker))
            if fallback is not None and float(fallback) > 0:
                prices[ticker] = float(fallback)
            continue
        prices[ticker] = float(_scalar(available.iloc[-1]["Close"]))
    return prices


def _build_strategy(config: Mapping[str, Any]):
    trigger = config.get("trigger", {})
    schedule = trigger.get("schedule", {})
    strategy_type = config.get("strategy", "threshold")
    strategy_classes = {
        "fixed_ratio": FixedRatioRebalancingStrategy,
        "threshold": ThresholdRebalancingStrategy,
    }
    try:
        strategy_class = strategy_classes[strategy_type]
    except KeyError as exc:
        raise ValueError(f"지원하지 않는 리밸런싱 전략: {strategy_type}") from exc
    return strategy_class(
        target_weights=config["target_weights"],
        invested_ratio=config.get("invested_ratio", 1.0),
        trigger_mode=trigger.get("mode", "threshold"),
        schedule_unit=schedule.get("unit", "day"),
        schedule_interval=schedule.get("interval", 1),
        drift_threshold_pct=trigger.get("drift_threshold_pct", 5.0),
        both_policy=trigger.get("both_policy", "any"),
        min_order_amount=config.get("min_order_amount", 0.0),
        max_order_amount=config.get("max_order_amount"),
    )


def _affordable_buy_quantity(tb, amount: float, price: float) -> float:
    """수수료를 포함해 현재 현금으로 가능한 매수 수량을 계산."""
    if amount <= 0 or price <= 0:
        return 0.0
    cash = float(tb.get_cash())
    amount = min(float(amount), cash)
    fee = float(tb._calc_fee(amount)) if hasattr(tb, "_calc_fee") else 0.0
    if amount + fee > cash and amount + fee > 0:
        amount *= cash / (amount + fee)
    return max(0.0, (amount - 1e-9) / price)


def run_portfolio_rebalancing_backtest(
    *,
    all_data: Dict[Tuple[str, str], Any],
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Optional[Dict[str, Any]] = None,
    test_broker_factory=None,
    verbose: bool = True,
    reset_brokers: bool = True,
    initial_state: Optional[Mapping[str, Any]] = None,
    initial_values: Optional[Mapping[str, float]] = None,
    initial_prices: Optional[Mapping[Tuple[str, str], float]] = None,
) -> Dict[str, Any]:
    """리밸런싱 전용 백테스트 실행.

    각 계좌의 ``rebalance`` 설정에서 목표 종목 비중과 트리거를 읽습니다.
    종목별 매도 주문을 먼저 체결한 뒤 매수 주문을 체결합니다.
    """
    if test_brokers is None:
        if test_broker_factory is None:
            raise ValueError("test_brokers 또는 test_broker_factory가 필요합니다.")
        test_brokers = test_broker_factory()
    elif reset_brokers:
        for broker in test_brokers.values():
            broker.reset()

    if not all_data:
        return build_empty_result(accounts, test_brokers, window_size=1)

    all_ts = sorted({ts for df in all_data.values() for ts in df.index})
    if not all_ts:
        return build_empty_result(accounts, test_brokers, window_size=1)

    strategies: Dict[str, Any] = {}
    for account_name, account in accounts.items():
        cfg = account.get("rebalance", {})
        if cfg.get("enabled", True):
            strategies[account_name] = _build_strategy(cfg)

    carried_state = initial_state or {}
    last_rebalanced_at: Dict[str, Optional[datetime]] = {
        name: carried_state.get("last_rebalanced_at", {}).get(name)
        for name in strategies
    }
    avg_costs: Dict[Tuple[str, str], float] = dict(carried_state.get("avg_costs", {}))
    trades: List[Dict[str, Any]] = []
    portfolio_history: List[Dict[str, Any]] = []

    for ts in all_ts:
        for account_name, strategy in strategies.items():
            account = accounts[account_name]
            market = account["market"]
            tb = test_brokers.get(account_name)
            if tb is None:
                continue

            target_tickers = list(strategy.target_weights)
            # The global timeline may contain bars from another market (for examples
            # crypto) on an equity holiday; never rebalance this account on stale prices.
            if any(
                (frame := all_data.get((market, ticker))) is None
                or frame.empty
                or ts not in frame.index
                for ticker in target_tickers
            ):
                continue
            holdings = dict(tb.get_holdings())
            prices = _latest_prices(
                all_data,
                market,
                sorted(set(target_tickers) | set(holdings)),
                ts,
                fallback_prices=initial_prices,
            )
            if any(ticker not in prices for ticker in target_tickers):
                continue

            if not strategy.should_trigger(
                now=ts,
                last_rebalanced_at=last_rebalanced_at[account_name],
                holdings=holdings,
                prices=prices,
                cash=tb.get_cash(),
            ):
                continue

            orders = strategy.calculate_orders(
                holdings=holdings,
                prices=prices,
                cash=tb.get_cash(),
            )
            executed = False
            for order in orders:
                price = prices[order.ticker]
                key = (account_name, order.ticker)
                if order.action is RebalanceAction.SELL:
                    qty = min(order.quantity, float(tb.get_sellable_qty(order.ticker)))
                    if qty <= 0:
                        continue
                    result = tb.market_sell(ticker=order.ticker, qty=qty, price=price)
                    if not result.get("success"):
                        continue
                    avg_price = avg_costs.get(key, price)
                    pnl = (price / avg_price - 1.0) * 100.0 if avg_price > 0 else 0.0
                    if tb.get_sellable_qty(order.ticker) <= 1e-12:
                        avg_costs.pop(key, None)
                    trades.append({
                        "time": ts, "account": account_name, "market": market,
                        "ticker": order.ticker, "action": "SELL", "price": price,
                        "quantity": qty, "revenue": result.get("revenue", 0.0),
                        "fee": result.get("fee", 0.0), "profit_rate": pnl,
                        "cash_after": tb.get_cash(), "reason": order.reason,
                        "trade_type": "REBALANCE",
                    })
                else:
                    qty = _affordable_buy_quantity(tb, order.amount, price)
                    if qty <= 0:
                        continue
                    previous_qty = float(tb.get_sellable_qty(order.ticker))
                    result = tb.market_buy(ticker=order.ticker, qty=qty, price=price)
                    if not result.get("success"):
                        continue
                    previous_avg = avg_costs.get(key, price)
                    avg_costs[key] = (
                        previous_qty * previous_avg + qty * price
                    ) / (previous_qty + qty)
                    trades.append({
                        "time": ts, "account": account_name, "market": market,
                        "ticker": order.ticker, "action": "BUY", "price": price,
                        "quantity": qty, "cost": result.get("cost", 0.0),
                        "fee": result.get("fee", 0.0), "cash_after": tb.get_cash(),
                        "reason": order.reason, "trade_type": "REBALANCE",
                    })
                executed = True
                if verbose:
                    print(f"  REBALANCE [{account_name}] {order.action.value} {order.ticker}: {order.reason}")

            if executed or not orders:
                last_rebalanced_at[account_name] = ts

        per_account_cash = {}
        per_account_holdings = {}
        for account_name, tb in test_brokers.items():
            account = accounts[account_name]
            prices = _latest_prices(
                all_data,
                account["market"],
                list(tb.get_holdings()),
                ts,
                fallback_prices=initial_prices,
            )
            per_account_cash[account_name] = float(tb.get_cash())
            per_account_holdings[account_name] = sum(
                qty * prices.get(ticker, 0.0)
                for ticker, qty in tb.get_holdings().items()
            )
        portfolio_history.append({
            "time": ts,
            "cash": per_account_cash,
            "holdings": sum(per_account_holdings.values()),
            "total": sum(per_account_cash.values()) + sum(per_account_holdings.values()),
            "per_account_cash": per_account_cash,
            "per_account_holdings": per_account_holdings,
            "per_account_total": {
                name: per_account_cash[name] + per_account_holdings[name]
                for name in per_account_cash
            },
        })

    holdings_for_result = {}
    for account_name, tb in test_brokers.items():
        market = accounts[account_name]["market"]
        for ticker, quantity in tb.get_holdings().items():
            holdings_for_result[(account_name, ticker)] = {
                "quantity": quantity,
                "avg_price": avg_costs.get((account_name, ticker), 0.0),
                "buy_time": None,
                "market": market,
            }

    def last_close(market: str, ticker: str) -> float:
        df = all_data.get((market, ticker))
        if df is None or df.empty:
            return float((initial_prices or {}).get((market, ticker), 0.0))
        return float(_scalar(df.iloc[-1]["Close"]))

    result_accounts = deepcopy(accounts)
    for account_name, initial_value in (initial_values or {}).items():
        if account_name in result_accounts:
            result_accounts[account_name]["budget"] = float(initial_value)

    result = build_final_result(
        accounts=result_accounts,
        test_brokers=test_brokers,
        holdings=holdings_for_result,
        trades=trades,
        portfolio_history=portfolio_history,
        last_close_fn=last_close,
        window_size=1,
    )
    result["_engine_state"] = {
        "last_rebalanced_at": last_rebalanced_at,
        "avg_costs": avg_costs,
    }
    return result

