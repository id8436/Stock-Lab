from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from j1_data_pipeline.phase01_trading_engine.core.common import OrderUnitAdjuster

class BrokerBase(ABC):
    """모든 투자사 API의 공통 인터페이스

    수수료 정책과 주문 단위 규칙은 브로커 생성 시 인자로 지정합니다.
    각 브로커 서브클래스가 자신에게 맞는 기본값을 정의하고,
    인스턴스 생성 시 오버라이드할 수 있습니다.

    [주문 단위 규칙 형식]
    price_unit_rules / coin_unit_rules:
        key   : (min_price, max_price) 가격 범위 (min 이상, max 미만)
        value : 소수점 자릿수 (0 = 정수, 4 = 소수점 4자리 이하)
    """

    def __init__(self,
                 commission_rate: float = 0.0,   # 수수료 비율 (예: 0.0025 = 0.25%)
                 flat_fee: float = 0,             # 건당 고정 수수료 (원)
                 minimum_fee: float = 0,          # 최소 수수료 (원)
                 minimum_order: float = 0,        # 최소 주문금액 (원)
                 price_unit_rules: dict = None,   # 가격 단위 규칙
                 coin_unit_rules: dict = None,    # 수량 단위 규칙
                 ):
        self.commission_rate = commission_rate
        self.flat_fee = flat_fee
        self.minimum_fee = minimum_fee
        self.minimum_order = minimum_order
        # None이면 단순 정수 반올림 기본값 사용
        self.price_unit_rules = price_unit_rules if price_unit_rules is not None else {(0, float('inf')): 0}
        self.coin_unit_rules  = coin_unit_rules  if coin_unit_rules  is not None else {(0, float('inf')): 0}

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
    def get_sellable_qty(self, ticker: str) -> int:
        '''거래 전에 갯수 확인.'''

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

    @abstractmethod
    def get_ticker_info(self, ticker: str, **kwargs) -> Dict[str, Any]:
        """종목 현재가 정보 조회

        Returns:
            {'data': {'closing_price': 현재가, ...}} 형식
        """

    def get_trading_rules(self) -> dict:
        """이 브로커의 거래 규칙(수수료, 주문 단위, 최소금액 등)을 dict로 반환.

        TestBroker가 실제 브로커의 규칙을 복제할 때 사용합니다.
        API로 실시간 조회가 가능한 서브클래스는 오버라이드하여 동적 값을 반환할 수 있습니다.

        Returns:
            {
                'commission_rate': float,   # 수수료 비율
                'flat_fee': float,          # 건당 고정 수수료
                'minimum_fee': float,       # 최소 수수료
                'minimum_order': float,     # 최소 주문금액
                'price_unit_rules': dict,   # 가격 단위 규칙
                'coin_unit_rules': dict,    # 수량 단위 규칙
            }
        """
        return {
            'commission_rate': self.commission_rate,
            'flat_fee': self.flat_fee,
            'minimum_fee': self.minimum_fee,
            'minimum_order': self.minimum_order,
            'price_unit_rules': self.price_unit_rules,
            'coin_unit_rules': self.coin_unit_rules,
        }

    def estimate_slippage(self, ticker: str) -> Optional[float]:
        """호가창 스프레드 기반 슬리피지 추정 (비율).

        매도1호가와 매수1호가의 차이를 중간가 대비 비율로 반환합니다.
        서브클래스에서 오버라이드하여 실제 호가 데이터를 활용할 수 있습니다.
        기본 구현은 None(추정 불가)을 반환합니다.

        Returns:
            float or None: 슬리피지 비율 (예: 0.001 = 0.1%). 추정 불가 시 None.
        """
        return None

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
