"""
TestBroker - 백테스트용 가상 브로커

실제 브로커(BrokerBase)의 거래 규칙(수수료, 주문 단위 등)을 그대로 복제하여
가상 잔고 위에서 매매를 시뮬레이션합니다.

- 데이터 조회(캔들, 현재가)는 source_broker에 위임(프록시)
- 주문 실행은 가상 잔고에서 수수료 + 슬리피지를 반영하여 처리
- 계좌별로 독립 인스턴스를 만들면 계좌 분리 시뮬레이션 가능
"""
import math
import pandas as pd
from typing import Dict, Any
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase


class TestBroker(BrokerBase):
    """
    백테스트용 가상 브로커.

    사용 예시는 하단 if __name__ == "__main__": 블록 참고
    """

    def __init__(self, source_broker: BrokerBase, budget: float,
                 payment_currency: str = 'KRW',
                 slippage_rate: float = 0.0):
        """
        Args:
            source_broker: 규칙 복제 + 데이터 조회에 사용할 실제 브로커
            budget: 초기 가용 현금
            payment_currency: 결제 통화 키 (기본 'KRW')
            slippage_rate: 슬리피지 비율 (기본 0.0, 예: 0.001 = 0.1%)
                           매수 시 price * (1 + slippage_rate),
                           매도 시 price * (1 - slippage_rate) 적용.
                           실제 값은 source_broker.estimate_slippage(ticker)로 참고 가능.
        """
        # 실제 브로커의 거래 규칙을 복제
        rules = source_broker.get_trading_rules()
        super().__init__(**rules)

        self._source = source_broker
        self.payment_currency = payment_currency
        self.slippage_rate = slippage_rate
        self._initial_budget = float(budget)

        # 가상 잔고: {통화코드: 수량}
        self.assets: Dict[str, float] = {payment_currency: float(budget)}

        # 거래 이력
        self.trade_log: list = []

    def reset(self, budget: float = None):
        """가상 잔고를 초기 상태로 리셋. 튜닝 루프에서 매 시행마다 호출.

        Args:
            budget: 새 초기 예산. None이면 최초 생성 시 budget 사용.
        """
        if budget is not None:
            self._initial_budget = float(budget)
        self.assets = {self.payment_currency: self._initial_budget}
        self.trade_log.clear()

    # ── 필수 메서드 (no-op / 가상) ───────────────────────────

    def connect(self):
        return True

    def cancel_order(self, order_id: str) -> bool:
        return True

    # ── 잔고 조회 ────────────────────────────────────────────

    def get_balance(self) -> pd.DataFrame:
        """가상 잔고를 DataFrame으로 반환"""
        rows = []
        for currency, qty in self.assets.items():
            if qty != 0 or currency == self.payment_currency:
                rows.append({'통화': currency, '보유수량': qty, '사용가능': qty})
        return pd.DataFrame(rows) if rows else pd.DataFrame()

    def get_sellable_qty(self, ticker: str) -> float:
        """가상 보유 수량 반환"""
        return self.assets.get(ticker, 0.0)

    # ── 데이터 조회 (프록시) ─────────────────────────────────

    def get_minute_candles(self, ticker: str, timeframe='1m',
                           count: int = 100, from_date=None, to_date=None,
                           **kwargs):
        return self._source.get_minute_candles(
            ticker=ticker, timeframe=timeframe,
            count=count, from_date=from_date, to_date=to_date, **kwargs)

    def get_ticker_info(self, ticker: str, **kwargs) -> Dict[str, Any]:
        return self._source.get_ticker_info(ticker=ticker, **kwargs)

    # ── 주문 실행 (가상) ─────────────────────────────────────

    def market_buy(self, ticker: str, qty: float, price: float = 0,
                   **kwargs) -> Dict[str, Any]:
        """시장가 매수 시뮬레이션.

        Args:
            ticker: 종목 코드
            qty: 매수 수량
            price: 매수 단가 (백테스트에서는 호출 측이 전달)
        """
        # 슬리피지: 매수 시 가격 불리하게 (상승)
        effective_price = price * (1 + self.slippage_rate)

        total = effective_price * qty
        fee = self._calc_fee(total)
        cost = math.ceil(total + fee)

        cash = self.assets.get(self.payment_currency, 0)
        if cost > cash:
            return {'success': False, 'error': f'잔액 부족 ({cash:,.0f} < {cost:,.0f})'}

        self.assets[self.payment_currency] = cash - cost
        self.assets[ticker] = self.assets.get(ticker, 0) + qty
        self.trade_log.append({
            'action': 'BUY', 'ticker': ticker,
            'qty': qty, 'price': price, 'effective_price': effective_price,
            'cost': cost, 'fee': fee})
        return {'success': True, 'ticker': ticker, 'qty': qty,
                'price': price, 'effective_price': effective_price,
                'cost': cost, 'fee': fee}

    def market_sell(self, ticker: str, qty: float, price: float = 0,
                    **kwargs) -> Dict[str, Any]:
        """시장가 매도 시뮬레이션."""
        held = self.assets.get(ticker, 0)
        if qty > held:
            return {'success': False, 'error': f'보유 부족 ({held} < {qty})'}

        # 슬리피지: 매도 시 가격 불리하게 (하락)
        effective_price = price * (1 - self.slippage_rate)

        total = effective_price * qty
        fee = self._calc_fee(total)
        revenue = math.floor(total - fee)

        self.assets[ticker] = held - qty
        self.assets[self.payment_currency] = self.assets.get(self.payment_currency, 0) + revenue
        self.trade_log.append({
            'action': 'SELL', 'ticker': ticker,
            'qty': qty, 'price': price, 'effective_price': effective_price,
            'revenue': revenue, 'fee': fee})
        return {'success': True, 'ticker': ticker, 'qty': qty,
                'price': price, 'effective_price': effective_price,
                'revenue': revenue, 'fee': fee}

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수 = 가격이 정해진 매수 (슬리피지 없음)"""
        return self.market_buy(ticker, qty, price)

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도 = 가격이 정해진 매도 (슬리피지 없음)"""
        return self.market_sell(ticker, qty, price)

    # ── 내부 유틸 ────────────────────────────────────────────

    def _calc_fee(self, amount: float) -> float:
        """수수료 계산 (비율 수수료 + 고정 수수료, 최소 수수료 적용)"""
        fee = amount * self.commission_rate + self.flat_fee
        return max(fee, self.minimum_fee)

    def get_cash(self) -> float:
        """현재 가용 현금"""
        return self.assets.get(self.payment_currency, 0)

    def get_holdings(self) -> Dict[str, float]:
        """현금을 제외한 보유 자산"""
        return {k: v for k, v in self.assets.items()
                if k != self.payment_currency and v > 0}

    def __repr__(self):
        cash = self.get_cash()
        holdings = self.get_holdings()
        slip = f", slippage={self.slippage_rate*100:.3f}%" if self.slippage_rate else ""
        return (f"TestBroker(cash={cash:,.0f}, "
                f"holdings={holdings}, "
                f"commission={self.commission_rate*100:.3f}%{slip})")


# ==================== 사용 예시 ====================
if __name__ == "__main__":
    from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker

    print("=" * 60)
    print("TestBroker 테스트")
    print("=" * 60)

    # 1) 실제 브로커 생성 (거래 규칙 복제용)
    real_broker = BithumbBroker()
    print(f"\n📋 거래 규칙: {real_broker.get_trading_rules()}")

    # 2) 슬리피지 추정 (실시간 호가 기반)
    estimated = real_broker.estimate_slippage("BTC")
    print(f"📊 BTC 현재 슬리피지 추정: {estimated*100:.4f}%" if estimated else "📊 슬리피지 추정 실패")

    # 3) 테스트 브로커 생성 (100만원, 슬리피지 0.05%)
    tb = TestBroker(source_broker=real_broker, budget=1_000_000, slippage_rate=0.0005)
    print(f"\n🏦 {tb}")

    # 4) 매수 테스트
    result = tb.market_buy(ticker='BTC', qty=0.001, price=50_000_000)
    print(f"\n🟢 매수: {result}")
    print(f"   → {tb}")

    # 5) 매도 테스트
    result = tb.market_sell(ticker='BTC', qty=0.001, price=51_000_000)
    print(f"\n🔴 매도: {result}")
    print(f"   → {tb}")

    # 6) reset 테스트 (튜닝 루프용)
    print(f"\n🔄 리셋 전: {tb}")
    tb.reset()
    print(f"🔄 리셋 후: {tb}")
    tb.reset(budget=2_000_000)
    print(f"🔄 새 예산으로 리셋: {tb}")

    print("=" * 60)

