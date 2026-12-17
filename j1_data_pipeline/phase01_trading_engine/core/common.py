import math

from decimal import Decimal, ROUND_DOWN

class OrderUnitAdjuster:
    def __init__(self, price_unit_rules, coin_unit_rules, min_order_amount):
        """
        Args:
            price_unit_rules (dict): 가격에 따른 최소 호가 단위 규칙
            coin_unit_rules (dict): 가격에 따른 최소 주문 수량 규칙
        """
        self.price_unit_rules = price_unit_rules
        self.coin_unit_rules = coin_unit_rules
        self.min_order_amount = min_order_amount

    def adjust_price(self, current):
        """가격(current)을 최소 호가 단위에 맞춰 조정.
        """
        for price_range, unit in self.price_unit_rules.items():
            min_price, max_price = price_range
            if min_price <= current < max_price:
                price_unit = unit
                break
        else:  # 가격이 어떤 범위에도 해당하지 않는 경우
            price_unit = min(self.price_unit_rules.values())  # 최소 단위로 설정

        current = float(current)
        current = round(current, price_unit)
        if current > self.min_order_amount:
            current = int(current)
        return current

    def adjust_quantity(self, num_coin, current):
        """수량(num_coin)을 최소 주문 단위에 맞춰 조정. 현재가에 따라 갯수가 달라짐."""
        for price_range, unit in self.coin_unit_rules.items():
            min_price, max_price = price_range
            if min_price <= current < max_price:  # num_coin 기준으로 변경
                coin_unit = unit
                break
        else:  # 가격이 어떤 범위에도 해당하지 않는 경우
            coin_unit = min(self.coin_unit_rules.values())  # 최소 단위로 설정

        # 내림 처리. 굳이...? 최소금액 이상이어야 해서 round면 될듯?
        # multiplier = 10 ** coin_unit
        # num_coin = math.floor(num_coin * multiplier) / multiplier

        # 부동소수점 오차 제거
        num_coin = round(num_coin, coin_unit)

        return num_coin

    def normalize_order(self, num_coin, current=0):
        """최소 호가 단위와 최소 구매 단위에 맞추기"""
        current = self.adjust_price(current)
        num_coin = self.adjust_quantity(num_coin, current)

        if current * num_coin < self.min_order_amount:
            print(f'최소주문금액({self.min_order_amount})에 미치지 못함.')
            print("조정된 가격:", current)
            print("조정된 수량:", num_coin)
            print(f"총 구매 시도액:{current * num_coin}")
        return current, num_coin

if __name__ == '__main__':  # 테스트용.
    # 규칙 정의 (가격 범위: 최소 단위)

    price_unit_rules = {   # 금액에 대해선 어떤 상황에서도 소수점 이하는 다루지 않음.
        (0, float('inf')): 0,
    }
    coin_unit_rules = {
        (0, 100): 0,
        (100, 1000): 4,
        (1000, 10000): 4,
        (10000, 100000): 8,
        (100000, 1000000): 8,
        (1000000, float('inf')): 8,
    }

    # 클래스 인스턴스 생성
    adjuster = OrderUnitAdjuster(price_unit_rules, coin_unit_rules, min_order_amount=5000)

    # 가격, 수량 조정
    current_price = 1121.122315  # 현재 가격
    num_coin = 120.345324146236    # 구매 수량
    adjusted_price, adjusted_quantity = adjuster.normalize_order(num_coin, current_price)

    print("조정된 가격:", adjusted_price)
    print("조정된 수량:", adjusted_quantity)
