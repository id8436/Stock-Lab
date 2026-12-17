"""j2 리밸런싱 계획을 j5 공통 주문 dict로 변환하는 관리자."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from j2_strategies.rebalancing_strategy import ThresholdRebalancingStrategy
from j2_strategies.rebalancing_strategy.fixed_ratio_rebalancing import FixedRatioRebalancingStrategy
from . import broker_resolver as br


class RebalanceManager:
    def __init__(self, engine):
        self.engine = engine
        self._last_rebalanced_at: Dict[str, Optional[datetime]] = {}
        self._pending_counts: Dict[str, int] = {}
        self.failed_markets: list[str] = []
        self._trading_state = getattr(engine, "trading_state", None)
        logs_dir = getattr(engine, "logs_dir", None)
        self._state_path = Path(logs_dir) / "rebalance_state.json" if logs_dir and self._trading_state is None else None
        self._load_state()

    def restore_account_state(self) -> None:
        state = self._trading_state
        self._last_rebalanced_at = {
            market: datetime.fromisoformat(timestamp)
            for market in state.account_ids
            if (timestamp := state.account(market).get("last_rebalanced_at"))
        }

    def _load_state(self) -> None:
        """Restore weekly cadence state across J5 process restarts."""
        if self._state_path is None:
            return
        try:
            payload = json.loads(self._state_path.read_text(encoding="utf-8"))
            timestamps = payload.get("last_rebalanced_at", {})
            if not isinstance(timestamps, dict):
                raise ValueError("last_rebalanced_at must be an object")
            for market, value in timestamps.items():
                if not isinstance(market, str) or not isinstance(value, str):
                    continue
                timestamp = datetime.fromisoformat(value)
                if timestamp.tzinfo is not None:
                    raise ValueError("timezone-aware rebalance timestamps are unsupported")
                self._last_rebalanced_at[market] = timestamp
        except FileNotFoundError:
            return
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            self.engine.log(f"리밸런싱 상태를 읽지 못했습니다: {exc}", "WARN")

    def _save_state(self) -> None:
        """Atomically persist rebalance timestamps for the next process start."""
        if self._trading_state is not None:
            for market, timestamp in self._last_rebalanced_at.items():
                self._trading_state.account(market)["last_rebalanced_at"] = timestamp.isoformat()
            self._trading_state.save()
            return
        if self._state_path is None:
            return
        payload = {
            "last_rebalanced_at": {
                market: timestamp.isoformat()
                for market, timestamp in self._last_rebalanced_at.items()
                if timestamp is not None
            }
        }
        temporary_path = self._state_path.with_suffix(".tmp")
        try:
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            temporary_path.replace(self._state_path)
        except OSError as exc:
            self.engine.log(f"리밸런싱 상태를 저장하지 못했습니다: {exc}", "WARN")

    def is_enabled(self) -> bool:
        return bool(getattr(self.engine.config, "ENABLE_REBALANCING", False))

    @staticmethod
    def _build_strategy(profile: Mapping[str, Any]):
        config = profile.get("rebalance", {})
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

    def _portfolio_state(self, market: str, broker, use_shadow: bool):
        payment_currency = br.get_payment_currency(self.engine.config, market)
        if use_shadow and self.engine.shadow.is_enabled():
            source = self.engine.shadow.get_or_create(market, broker)
            if source is not None:
                return dict(source.get_holdings()), float(source.get_cash())

        assets = br.build_assets_from_balance(broker.get_balance(), payment_currency)
        cash = float(assets.pop(payment_currency, 0.0))
        return assets, cash

    @staticmethod
    def _prices_from_market_data(
        market: str,
        target_tickers,
        market_data: Mapping[str, Mapping[str, Any]],
    ) -> Dict[str, float]:
        prices: Dict[str, float] = {}
        for ticker in target_tickers:
            item = market_data.get(ticker)
            if not item or item.get("market") != market:
                continue
            df = item.get("raw")
            if df is None or df.empty:
                continue
            prices[ticker] = float(df["Close"].iloc[-1])
        return prices

    def generate_signals(
        self,
        market_data: Mapping[str, Mapping[str, Any]],
        *,
        now: Optional[datetime] = None,
        use_shadow: bool = False,
    ) -> List[Dict[str, Any]]:
        """매도 우선 순서의 j5 주문 신호를 생성."""
        self._pending_counts.clear()
        self.failed_markets.clear()
        if not self.is_enabled():
            return []

        now = now or datetime.now()
        signals: List[Dict[str, Any]] = []
        profiles = getattr(self.engine.config, "MARKET_PROFILES", {})
        for market, profile in profiles.items():
            config = profile.get("rebalance", {})
            if not config.get("enabled", False):
                continue
            try:
                strategy = self._build_strategy(profile)
                broker = self.engine._get_broker_for_market(market)
                if broker is None:
                    self.failed_markets.append(market)
                    continue
                holdings, cash = self._portfolio_state(market, broker, use_shadow)
                holdings = {
                    ticker: float(holdings.get(ticker, 0.0))
                    for ticker in strategy.target_weights
                    if float(holdings.get(ticker, 0.0)) > 0
                }
                tickers = sorted(strategy.target_weights)
                prices = self._prices_from_market_data(market, tickers, market_data)
                if any(ticker not in prices for ticker in strategy.target_weights):
                    self.failed_markets.append(market)
                    self.engine.log(f" [{market}] 리밸런싱 가격 데이터 부족", "WARN")
                    continue

                last = self._last_rebalanced_at.get(market)
                if not strategy.should_trigger(
                    now=now,
                    last_rebalanced_at=last,
                    holdings=holdings,
                    prices=prices,
                    cash=cash,
                ):
                    continue

                orders = strategy.calculate_orders(
                    holdings=holdings,
                    prices=prices,
                    cash=cash,
                )
                for order in orders:
                    safe_quantity = max(0.0, float(order.quantity) * (1.0 - 1e-12))
                    signals.append({
                        "ticker": order.ticker,
                        "market": market,
                        "action": order.action.value,
                        "quantity": safe_quantity,
                        "target_price": 0.0,
                        "timestamp": now.isoformat(),
                        "trade_type": "REBALANCE",
                        "reason": order.reason,
                        "drift_pct": order.drift_pct,
                    })
                self._pending_counts[market] = len(orders)
                # 주문이 없으면 이미 목표 비중이므로 시간 트리거를 소진한다.
                if not orders:
                    self._last_rebalanced_at[market] = now
                self.engine.log(
                    f" [{market}] 리밸런싱 주문 계획: {len(orders)}개",
                    "INFO",
                )
            except Exception as exc:
                self.failed_markets.append(market)
                self.engine.log(f" [{market}] 리밸런싱 계산 실패: {exc}", "ERROR")
        return signals

    def mark_executed(self, results: List[Dict[str, Any]], now: Optional[datetime] = None) -> None:
        """성공한 리밸런싱 주문이 있는 시장의 마지막 실행 시각을 갱신."""
        executed_at = now or datetime.now()
        success_counts: Dict[str, int] = {}
        state_changed = False
        for result in results:
            if result.get("success") and result.get("trade_type") == "REBALANCE":
                market = result["market"]
                success_counts[market] = success_counts.get(market, 0) + 1
        for market, planned_count in list(self._pending_counts.items()):
            if planned_count == 0 or success_counts.get(market, 0) >= planned_count:
                self._last_rebalanced_at[market] = executed_at
                self._pending_counts.pop(market, None)
                state_changed = True
        if state_changed:
            self._save_state()




