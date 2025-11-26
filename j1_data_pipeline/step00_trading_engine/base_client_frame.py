from abc import ABC, abstractmethod
from typing import Dict, List, Any
from j1_data_pipeline.step00_trading_engine.common import OrderUnitAdjuster

class BrokerBase(ABC):
    """모든 투자사 API의 공통 인터페이스"""
    # 수수료 정책 (기본값, 각 브로커에서 오버라이드 가능)
    commission_rate = 0.0025  # 수수료(비율)
    flat_fee = 0              # 수수료(고정)
    minimum_fee = 0           # 수수료(최소)
    minimum_order = 0         # 최소 주문금액

    # 주문 단위 규칙 (각 브로커에서 오버라이드 가능)
    price_unit_rules = {  # 금액 단위 (소수점 자릿수)
        (0, float('inf')): 0,
    }
    coin_unit_rules = {  # 수량 단위 (소수점 자릿수)
        (0, 100): 0,
        (100, 1000): 4,
        (1000, 10000): 4,
        (10000, 100000): 8,
        (100000, 1000000): 8,
        (1000000, float('inf')): 8,
    }

    @abstractmethod
    def connect(self):
        """API 연결 및 토큰 반환."""

    @abstractmethod
    def get_balance(self):
        """계좌 잔고 조회"""

    @abstractmethod
    def market_buy(self, ticker: str, qty: float) -> Dict[str, Any]:
        """시장가 매수"""

    @abstractmethod
    def market_sell(self, ticker: str, qty: float) -> Dict[str, Any]:
        """시장가 매도"""

    @abstractmethod
    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수"""

    @abstractmethod
    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도"""

    @abstractmethod
    def get_minute_candles(self, ticker: str, timeframe = '1m',
                            count: int = 100,
                            from_date = None,
                            to_date = None
                             ):
        """캔들 데이터 조회 (분봉)"""

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """주문 취소"""

    def normalize_order(self, target_price, qty):
        """주문을 거래소 규칙에 맞게 정규화 (공통 로직)

        Args:
            target_price: 목표 가격
            qty: 주문 수량

        Returns:
            (조정된 가격, 조정된 수량)

        자식 클래스에서 클래스변수인 price_unit_rules, coin_unit_rules를 오버라이드하여 사용
        """
        adjuster = OrderUnitAdjuster(
            self.price_unit_rules,
            self.coin_unit_rules,
            min_order_amount=self.minimum_order
        )
        adjusted_price, adjusted_quantity = adjuster.normalize_order(
            num_coin=qty,
            current=target_price
        )
        return adjusted_price, adjusted_quantity
