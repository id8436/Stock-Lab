"""포트폴리오 리밸런싱 공용 계약과 순수 계산 로직."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Iterable, List, Mapping, Optional


class RebalanceAction(Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass(frozen=True)
class RebalanceOrder:
    """브로커와 무관한 리밸런싱 주문 계획."""

    ticker: str
    action: RebalanceAction
    amount: float
    quantity: float
    current_weight: float
    target_weight: float
    drift_pct: float
    reason: str


class RebalancingStrategy(ABC):
    """전체 포트폴리오 상태를 받아 목표 비중 주문을 계산하는 계약."""

    SUPPORTED_TRIGGER_MODES = {"time", "threshold", "both"}
    SUPPORTED_BOTH_POLICIES = {"any", "all"}
    SUPPORTED_SCHEDULE_UNITS = {"minute", "hour", "day", "week", "month"}

    def __init__(
        self,
        *,
        target_weights: Mapping[str, float],
        invested_ratio: float = 1.0,
        trigger_mode: str = "threshold",
        schedule_unit: str = "day",
        schedule_interval: int = 1,
        drift_threshold_pct: float = 5.0,
        both_policy: str = "any",
        min_order_amount: float = 0.0,
        max_order_amount: Optional[float] = None,
    ):
        self.target_weights = {str(k): float(v) for k, v in target_weights.items()}
        self.invested_ratio = float(invested_ratio)
        self.trigger_mode = str(trigger_mode).lower()
        self.schedule_unit = str(schedule_unit).lower()
        self.schedule_interval = int(schedule_interval)
        self.drift_threshold_pct = float(drift_threshold_pct)
        self.both_policy = str(both_policy).lower()
        self.min_order_amount = float(min_order_amount)
        self.max_order_amount = None if max_order_amount is None else float(max_order_amount)
        self.validate()

    def validate(self) -> None:
        if not self.target_weights:
            raise ValueError("target_weights는 비어 있을 수 없습니다.")
        if any(weight < 0 for weight in self.target_weights.values()):
            raise ValueError("종목별 목표 비중은 음수일 수 없습니다.")
        if abs(sum(self.target_weights.values()) - 1.0) > 1e-8:
            raise ValueError("target_weights의 종목별 비중 합은 1.0이어야 합니다.")
        if not 0.0 <= self.invested_ratio <= 1.0:
            raise ValueError("invested_ratio는 0.0~1.0이어야 합니다.")
        if self.trigger_mode not in self.SUPPORTED_TRIGGER_MODES:
            raise ValueError(f"지원하지 않는 trigger_mode: {self.trigger_mode}")
        if self.schedule_unit not in self.SUPPORTED_SCHEDULE_UNITS:
            raise ValueError(f"지원하지 않는 schedule_unit: {self.schedule_unit}")
        if self.schedule_interval <= 0:
            raise ValueError("schedule_interval은 1 이상이어야 합니다.")
        if self.drift_threshold_pct < 0:
            raise ValueError("drift_threshold_pct는 0 이상이어야 합니다.")
        if self.both_policy not in self.SUPPORTED_BOTH_POLICIES:
            raise ValueError("both_policy는 'any' 또는 'all'이어야 합니다.")
        if self.min_order_amount < 0:
            raise ValueError("min_order_amount는 0 이상이어야 합니다.")
        if self.max_order_amount is not None and self.max_order_amount <= 0:
            raise ValueError("max_order_amount는 양수여야 합니다.")
        if self.max_order_amount is not None and self.max_order_amount < self.min_order_amount:
            raise ValueError("max_order_amount는 min_order_amount 이상이어야 합니다.")

    def target_portfolio_weights(self) -> Dict[str, float]:
        """현금까지 포함한 전체 포트폴리오 기준 종목별 목표 비중."""
        return {
            ticker: self.invested_ratio * weight
            for ticker, weight in self.target_weights.items()
        }

    def calculate_weights(
        self,
        *,
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> tuple[float, Dict[str, float], Dict[str, float]]:
        """(총 평가액, 종목별 평가액, 현재 비중)을 반환."""
        tickers = set(self.target_weights) | set(holdings)
        values: Dict[str, float] = {}
        for ticker in tickers:
            qty = max(0.0, float(holdings.get(ticker, 0.0)))
            price = max(0.0, float(prices.get(ticker, 0.0)))
            values[ticker] = qty * price
        total = max(0.0, float(cash)) + sum(values.values())
        weights = {
            ticker: (value / total if total > 0 else 0.0)
            for ticker, value in values.items()
        }
        return total, values, weights

    def max_drift_pct(
        self,
        *,
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> float:
        _, _, current = self.calculate_weights(holdings=holdings, prices=prices, cash=cash)
        target = self.target_portfolio_weights()
        tickers = set(current) | set(target)
        return max(
            (abs(current.get(t, 0.0) - target.get(t, 0.0)) * 100.0 for t in tickers),
            default=0.0,
        )

    def is_time_due(self, now: datetime, last_rebalanced_at: Optional[datetime]) -> bool:
        if last_rebalanced_at is None:
            return True
        if now < last_rebalanced_at:
            return False
        if self.schedule_unit == "month":
            elapsed_months = (now.year - last_rebalanced_at.year) * 12 + now.month - last_rebalanced_at.month
            return elapsed_months >= self.schedule_interval
        if self.schedule_unit == "week":
            # Weekly intervals are calendar-week anchored (Monday), not rolling 7-day delays.
            current_week = now.date() - timedelta(days=now.weekday())
            last_week = last_rebalanced_at.date() - timedelta(days=last_rebalanced_at.weekday())
            elapsed_weeks = (current_week - last_week).days // 7
            return elapsed_weeks >= self.schedule_interval
        unit = {
            "minute": timedelta(minutes=1),
            "hour": timedelta(hours=1),
            "day": timedelta(days=1),
        }[self.schedule_unit]
        return now - last_rebalanced_at >= unit * self.schedule_interval

    def should_trigger(
        self,
        *,
        now: datetime,
        last_rebalanced_at: Optional[datetime],
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> bool:
        time_due = self.is_time_due(now, last_rebalanced_at)
        threshold_due = self.max_drift_pct(
            holdings=holdings, prices=prices, cash=cash
        ) >= self.drift_threshold_pct
        if self.trigger_mode == "time":
            return time_due
        if self.trigger_mode == "threshold":
            return threshold_due
        return (time_due and threshold_due) if self.both_policy == "all" else (time_due or threshold_due)

    @abstractmethod
    def calculate_orders(
        self,
        *,
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> List[RebalanceOrder]:
        """매도 우선 순서의 주문 계획을 반환."""
        raise NotImplementedError

    @staticmethod
    def sort_sell_first(orders: Iterable[RebalanceOrder]) -> List[RebalanceOrder]:
        return sorted(
            orders,
            key=lambda order: (0 if order.action is RebalanceAction.SELL else 1, -order.amount),
        )


