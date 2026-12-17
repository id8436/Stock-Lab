"""고정 비율 포트폴리오 리밸런싱 전략."""
from __future__ import annotations

from typing import List, Mapping

from .base_rebalancing import RebalanceAction, RebalanceOrder, RebalancingStrategy


class FixedRatioRebalancingStrategy(RebalancingStrategy):
    """고정 비율 기반 포트폴리오 리밸런싱 전략.
    
    이 전략은 사용자가 지정한 고정 비율에 따라 포트폴리오를 자동으로 정리합니다.
    """
    
    def calculate_orders(
        self,
        *,
        holdings: Mapping[str, float],
        prices: Mapping[str, float],
        cash: float,
    ) -> List[RebalanceOrder]:
        """고정 비율 기반 주문 계획 계산."""
        total, values, current_weights = self.calculate_weights(
            holdings=holdings,
            prices=prices,
            cash=cash,
        )
        if total <= 0:
            return []
        
        # 고정 비율 기반 목표 비중 사용
        target_weights = self.target_portfolio_weights()
        orders: List[RebalanceOrder] = []
        
        for ticker in sorted(set(values) | set(target_weights)):
            price = float(prices.get(ticker, 0.0))
            if price <= 0:
                continue

            current_weight = current_weights.get(ticker, 0.0)
            target_weight = target_weights.get(ticker, 0.0)
            
            # 현재 보유량과 목표 비중에 따른 차이 계산
            current_value = values.get(ticker, 0.0)
            target_value = total * target_weight
            delta_amount = target_value - current_value
            
            # 최소 주문 금액 이상일 때만 주문 생성
            total_amount = abs(delta_amount)
            if total_amount <= 1e-8 or total_amount < self.min_order_amount:
                continue

            action = RebalanceAction.BUY if delta_amount > 0 else RebalanceAction.SELL
            if action is RebalanceAction.SELL:
                # 매도 시 현재 보유량 제한
                current_qty = float(holdings.get(ticker, 0.0))
                max_sell_value = current_qty * price
                total_amount = min(total_amount, max_sell_value)

            drift_pct = (current_weight - target_weight) * 100.0
            remaining = total_amount
            
            # 주문 금액을 최대 주문 금액으로 분할하여 생성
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


# 테스트용 샘플 데이터
if __name__ == "__main__":
    # 고정 비율 리밸런싱 전략 테스트
    print("고정 비율 리밸런싱 전략 테스트")
    
    # 예시: BTC 50%, ETH 30%, XRP 20% 비율로 구성된 포트폴리오
    target_weights = {
        'BTC': 0.5,
        'ETH': 0.3,
        'XRP': 0.2
    }
    
    strategy = FixedRatioRebalancingStrategy(
        target_weights=target_weights,
        invested_ratio=1.0,
        trigger_mode="threshold",
        drift_threshold_pct=5.0,
        min_order_amount=10000,
        max_order_amount=1000000
    )
    
    print(f"목표 비중: {strategy.target_weights}")
    print("✅ 테스트 완료!")
