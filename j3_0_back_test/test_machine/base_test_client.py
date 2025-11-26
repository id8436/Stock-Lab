"""
백테스팅용 클라이언트 기본 클래스
실제 API 호출 없이 과거 데이터로 시뮬레이션
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import pandas as pd


@dataclass
class Order:
    """주문 정보"""
    order_id: str
    symbol: str
    order_type: str  # 'market_buy', 'market_sell', 'limit_buy', 'limit_sell'
    qty: float
    price: Optional[float]  # 시장가는 None
    status: str  # 'pending', 'filled', 'cancelled'
    created_at: datetime
    filled_at: Optional[datetime] = None
    filled_price: Optional[float] = None
    filled_qty: float = 0.0


@dataclass
class Position:
    """포지션 정보"""
    symbol: str
    qty: float
    avg_price: float
    current_price: float = 0.0

    @property
    def total_cost(self) -> float:
        """총 매입금액"""
        return self.qty * self.avg_price

    @property
    def current_value(self) -> float:
        """현재 평가금액"""
        return self.qty * self.current_price

    @property
    def profit_loss(self) -> float:
        """평가손익"""
        return self.current_value - self.total_cost

    @property
    def profit_rate(self) -> float:
        """수익률 (%)"""
        if self.total_cost == 0:
            return 0.0
        return (self.profit_loss / self.total_cost) * 100


class BaseTestClient(ABC):
    """백테스팅용 클라이언트 기본 클래스"""

    def __init__(self, initial_cash: float = 10000000.0, fee_rate: float = 0.0015):
        """
        Args:
            initial_cash: 초기 현금
            fee_rate: 수수료율 (기본 0.15%)
        """
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.fee_rate = fee_rate

        # 포지션 관리 {symbol: Position}
        self.positions: Dict[str, Position] = {}

        # 주문 관리
        self.orders: Dict[str, Order] = {}
        self.order_sequence = 0

        # 거래 기록
        self.trade_history: List[Dict[str, Any]] = []

        # 현재 시뮬레이션 시간
        self.current_time: Optional[datetime] = None

        # 가격 데이터 (백테스팅용)
        self.price_data: Dict[str, pd.DataFrame] = {}

    def _generate_order_id(self) -> str:
        """주문 ID 생성"""
        self.order_sequence += 1
        return f"TEST_{self.order_sequence:06d}"

    def _calculate_fee(self, amount: float) -> float:
        """수수료 계산"""
        return amount * self.fee_rate

    def _get_current_price(self, symbol: str) -> Optional[float]:
        """현재 가격 조회 (백테스팅용)"""
        if symbol not in self.price_data:
            return None

        df = self.price_data[symbol]
        if self.current_time is None:
            # 시간이 설정되지 않았으면 가장 최근 가격
            return df.iloc[-1]['Close']

        # 현재 시간의 가격 찾기
        mask = df.index <= self.current_time
        if mask.any():
            return df[mask].iloc[-1]['Close']

        return None

    def set_price_data(self, symbol: str, data: pd.DataFrame):
        """가격 데이터 설정 (OHLCV 형식, index는 datetime)"""
        self.price_data[symbol] = data

    def set_current_time(self, time: datetime):
        """현재 시뮬레이션 시간 설정"""
        self.current_time = time
        # 보유 포지션의 현재가 업데이트
        for symbol, position in self.positions.items():
            current_price = self._get_current_price(symbol)
            if current_price:
                position.current_price = current_price

    @abstractmethod
    def _execute_market_order(self, order: Order) -> bool:
        """시장가 주문 체결 (거래소별 구현)"""
        pass

    @abstractmethod
    def _execute_limit_order(self, order: Order) -> bool:
        """지정가 주문 체결 (거래소별 구현)"""
        pass

    def market_buy(self, symbol: str, qty: float) -> Dict[str, Any]:
        """시장가 매수 주문"""
        order_id = self._generate_order_id()
        order = Order(
            order_id=order_id,
            symbol=symbol,
            order_type='market_buy',
            qty=qty,
            price=None,
            status='pending',
            created_at=self.current_time or datetime.now()
        )

        self.orders[order_id] = order

        # 즉시 체결 시도
        success = self._execute_market_order(order)

        return {
            "success": success,
            "order_id": order_id,
            "symbol": symbol,
            "qty": qty,
            "type": "market_buy",
            "status": order.status
        }

    def market_sell(self, symbol: str, qty: float) -> Dict[str, Any]:
        """시장가 매도 주문"""
        # 보유 수량 체크
        if symbol not in self.positions or self.positions[symbol].qty < qty:
            return {
                "success": False,
                "error": "보유 수량 부족",
                "symbol": symbol,
                "qty": qty
            }

        order_id = self._generate_order_id()
        order = Order(
            order_id=order_id,
            symbol=symbol,
            order_type='market_sell',
            qty=qty,
            price=None,
            status='pending',
            created_at=self.current_time or datetime.now()
        )

        self.orders[order_id] = order

        # 즉시 체결 시도
        success = self._execute_market_order(order)

        return {
            "success": success,
            "order_id": order_id,
            "symbol": symbol,
            "qty": qty,
            "type": "market_sell",
            "status": order.status
        }

    def limit_buy(self, symbol: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수 주문"""
        order_id = self._generate_order_id()
        order = Order(
            order_id=order_id,
            symbol=symbol,
            order_type='limit_buy',
            qty=qty,
            price=price,
            status='pending',
            created_at=self.current_time or datetime.now()
        )

        self.orders[order_id] = order

        return {
            "success": True,
            "order_id": order_id,
            "symbol": symbol,
            "qty": qty,
            "price": price,
            "type": "limit_buy",
            "status": order.status
        }

    def limit_sell(self, symbol: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도 주문"""
        # 보유 수량 체크
        if symbol not in self.positions or self.positions[symbol].qty < qty:
            return {
                "success": False,
                "error": "보유 수량 부족",
                "symbol": symbol,
                "qty": qty
            }

        order_id = self._generate_order_id()
        order = Order(
            order_id=order_id,
            symbol=symbol,
            order_type='limit_sell',
            qty=qty,
            price=price,
            status='pending',
            created_at=self.current_time or datetime.now()
        )

        self.orders[order_id] = order

        return {
            "success": True,
            "order_id": order_id,
            "symbol": symbol,
            "qty": qty,
            "price": price,
            "type": "limit_sell",
            "status": order.status
        }

    def cancel_order(self, order_id: str) -> bool:
        """주문 취소"""
        if order_id not in self.orders:
            return False

        order = self.orders[order_id]
        if order.status == 'pending':
            order.status = 'cancelled'
            return True

        return False

    def get_balance(self) -> Dict[str, Any]:
        """잔고 조회"""
        holdings = []
        total_value = self.cash

        for symbol, position in self.positions.items():
            if position.qty > 0:
                holdings.append({
                    "symbol": symbol,
                    "qty": position.qty,
                    "avg_price": position.avg_price,
                    "current_price": position.current_price,
                    "eval_amt": position.current_value,
                    "profit_loss": position.profit_loss,
                    "profit_rate": position.profit_rate
                })
                total_value += position.current_value

        return {
            "cash": self.cash,
            "total_value": total_value,
            "holdings": holdings
        }

    def get_positions(self) -> List[Dict[str, Any]]:
        """보유 포지션 조회"""
        positions = []
        for symbol, position in self.positions.items():
            if position.qty > 0:
                positions.append({
                    "symbol": symbol,
                    "qty": position.qty,
                    "avg_price": position.avg_price,
                    "current_price": position.current_price
                })
        return positions

    def get_trade_history(self) -> List[Dict[str, Any]]:
        """거래 내역 조회"""
        return self.trade_history

    def get_performance_summary(self) -> Dict[str, Any]:
        """백테스팅 성과 요약"""
        balance = self.get_balance()
        total_value = balance['total_value']
        profit = total_value - self.initial_cash
        profit_rate = (profit / self.initial_cash) * 100

        return {
            "initial_cash": self.initial_cash,
            "final_value": total_value,
            "profit": profit,
            "profit_rate": profit_rate,
            "total_trades": len(self.trade_history),
            "cash": self.cash,
            "positions_count": len([p for p in self.positions.values() if p.qty > 0])
        }

    def reset(self):
        """상태 초기화"""
        self.cash = self.initial_cash
        self.positions.clear()
        self.orders.clear()
        self.trade_history.clear()
        self.order_sequence = 0
        self.current_time = None

