"""고정 비율 리밸런싱 전략 테스트 코드"""
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from j2_strategies.rebalancing_strategy.fixed_ratio_rebalancing import FixedRatioRebalancingStrategy

def test_fixed_ratio_strategy():
    """고정 비율 리밸런싱 전략 테스트"""
    
    # 목표 비중 설정 (예시)
    target_weights = {
        'BTC': 0.5,  # 비트코인 50%
        'ETH': 0.3,  # 이더리움 30%
        'XRP': 0.2   # 리플 20%
    }
    
    print("🧪 고정 비율 리밸런싱 전략 테스트")
    print(f"🎯 목표 비중: {target_weights}")
    
    # 전략 인스턴스 생성
    strategy = FixedRatioRebalancingStrategy(
        target_weights=target_weights,
        invested_ratio=1.0,
        trigger_mode="threshold",
        drift_threshold_pct=5.0,
        min_order_amount=10000,
        max_order_amount=1000000
    )
    
    print("✅ 전략 인스턴스 생성 완료")
    
    # 테스트 데이터 설정
    holdings = {
        'BTC': 0.5,   # 비트코인 0.5개 보유
        'ETH': 1.2,   # 이더리움 1.2개 보유
        'XRP': 1000   # 리플 1000개 보유
    }
    
    prices = {
        'BTC': 50000000,  # 비트코인 가격 50,000,000 KRW
        'ETH': 3000000,   # 이더리움 가격 3,000,000 KRW
        'XRP': 300        # 리플 가격 300 KRW
    }
    
    cash = 1000000  # 현금 1,000,000 KRW
    
    print(f"💰 보유 자산: {holdings}")
    print(f"💰 현재 가격: {prices}")
    print(f"💰 현금: {cash:,} KRW")
    
    # 주문 계획 계산
    orders = strategy.calculate_orders(
        holdings=holdings,
        prices=prices,
        cash=cash
    )
    assert orders, "현재 보유 비중과 목표 비중이 다르므로 리밸런싱 주문이 있어야 합니다."
    assert all(order.ticker in target_weights for order in orders)

    print(f"\n📋 계산된 주문 수: {len(orders)}")
    
    if orders:
        for i, order in enumerate(orders, 1):
            print(f"   {i}. {order.action.value} {order.ticker}: "
                  f"{order.quantity:.4f}개, "
                  f"{order.amount:,.0f} KRW")
    else:
        print("   주문 없음 - 리밸런싱 필요 없음")
    
    # 괴리율 계산
    max_drift = strategy.max_drift_pct(
        holdings=holdings,
        prices=prices,
        cash=cash
    )
    
    print(f"\n📊 최대 괴리율: {max_drift:.2f}%")
    

if __name__ == "__main__":
    test_fixed_ratio_strategy()
