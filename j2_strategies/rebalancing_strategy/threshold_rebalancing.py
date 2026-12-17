"""목표 비중과 현재 비중의 차이를 맞추는 임계값 리밸런싱."""
from __future__ import annotations

from typing import List, Mapping

from .base_rebalancing import RebalanceAction, RebalanceOrder, RebalancingStrategy


class ThresholdRebalancingStrategy(RebalancingStrategy):
    """시간/괴리율 트리거와 목표 비중을 함께 지원하는 기본 구현."""

    def calculate_orders(
        self,
        *,
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> List[RebalanceOrder]:
        total, values, current_weights = self.calculate_weights(
            holdings=holdings,
            prices=prices,
            cash=cash,
        )
        if total <= 0:
            return []

        target_weights = self.target_portfolio_weights()
        orders: List[RebalanceOrder] = []
        for ticker in sorted(set(values) | set(target_weights)):
            price = float(prices.get(ticker, 0.0))
            if price <= 0:
                continue

            current_weight = current_weights.get(ticker, 0.0)
            target_weight = target_weights.get(ticker, 0.0)
            delta_amount = total * target_weight - values.get(ticker, 0.0)
            total_amount = abs(delta_amount)
            if total_amount <= 1e-8 or total_amount < self.min_order_amount:
                continue

            action = RebalanceAction.BUY if delta_amount > 0 else RebalanceAction.SELL
            if action is RebalanceAction.SELL:
                total_amount = min(
                    total_amount,
                    max(0.0, float(holdings.get(ticker, 0.0))) * price,
                )

            drift_pct = (current_weight - target_weight) * 100.0
            remaining = total_amount
            while remaining >= self.min_order_amount and remaining > 1e-8:
                amount = (
                    min(remaining, self.max_order_amount)
                    if self.max_order_amount is not None
                    else remaining
                )
                orders.append(RebalanceOrder(
                    ticker=ticker,
                    action=action,
                    amount=amount,
                    quantity=amount / price,
                    current_weight=current_weight,
                    target_weight=target_weight,
                    drift_pct=drift_pct,
                    reason=(
                        f"현재 {current_weight * 100:.2f}% → 목표 {target_weight * 100:.2f}% "
                        f"(괴리 {drift_pct:+.2f}%p)"
                    ),
                ))
                remaining -= amount

        return self.sort_sell_first(orders)

