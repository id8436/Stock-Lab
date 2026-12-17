"""Shadow 트레이딩 관리자 (TradingEngine 분해 2단계).

Shadow 트레이딩이란?
--------------------
실거래와 동일한 신호/수량으로 TestBroker (가상 자산) 에 미러 주문을 넣어
수수료 정책/슬리피지 가정의 정확성을 점검하는 검증 장치. 실거래에는 영향 없음.

분리 정책
---------
- TradingEngine 의 9개 Shadow 관련 메서드를 본 클래스로 모음.
- engine 참조를 통해 config / log / broker 캐시에 접근 (composition).
- TradingEngine 본체는 thin wrapper 메서드로 호환 유지.

테스트
------
실주문 분기 (KIS/Bithumb) 와 무관한 검증 장치이므로 단위 테스트에 가장 적합.
shadow_brokers 캐시 + trade_log 의 상태가 모두 본 클래스에 격리됨.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd

from j3_infrastructure.test_trading_client.test_broker import TestBroker
from . import broker_resolver as br


class ShadowManager:
    """엔진 내부에서 사용하는 Shadow 트레이딩 컴포넌트.

    상태:
        _shadow_brokers : {market: TestBroker}
        trade_log       : Shadow 미러 실행 로그 (실주문 사이클마다 reset)
    """

    def __init__(self, engine):
        self.engine = engine
        self._shadow_brokers: Dict[str, TestBroker] = {}
        self.trade_log: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 설정 조회
    # ------------------------------------------------------------------

    def is_enabled(self) -> bool:
        return bool(getattr(self.engine.config, 'ENABLE_SHADOW_TEST_ENGINE', False))

    def get_budget(self, market: str) -> float:
        profile = br.get_market_profile(self.engine.config, market)
        if isinstance(profile, dict) and profile.get('shadow_budget') is not None:
            return float(profile.get('shadow_budget'))
        budgets = getattr(self.engine.config, 'SHADOW_TEST_BUDGETS', {})
        if isinstance(budgets, dict) and market in budgets:
            return float(budgets[market])
        return float(getattr(self.engine.config, 'MAX_ORDER_AMOUNT', 0) * 10)

    def get_slippage(self, market: str) -> float:
        slippage = getattr(self.engine.config, 'SHADOW_TEST_SLIPPAGE_RATE', 0.0)
        if isinstance(slippage, dict):
            return float(slippage.get(market, 0.0))
        return float(slippage)

    # ------------------------------------------------------------------
    # 초기화
    # ------------------------------------------------------------------

    def pre_init(self) -> None:
        """엔진 시작 시 모든 시장에 대해 shadow 브로커를 미리 초기화한다."""
        for market in getattr(self.engine.config, 'tickers_block', {}).keys():
            try:
                broker = self.engine._get_broker_for_market(market)
                if broker is not None:
                    self.get_or_create(market, broker)
            except Exception as e:
                self.engine.log(f"🧪 Shadow 선행 초기화 실패 ({market}): {e}", 'WARN')

    def _sync_assets_from_real(self, market: str, source_broker, shadow: TestBroker) -> None:
        """실계좌 잔고를 shadow assets 에 주입. 최초 1회만 호출."""
        if not bool(getattr(self.engine.config, 'SHADOW_INIT_FROM_REAL_ASSETS', True)):
            return

        try:
            balance_df = source_broker.get_balance()
            payment_currency = br.get_payment_currency(self.engine.config, market)
            parsed_assets = br.build_assets_from_balance(balance_df, payment_currency)
            if not parsed_assets:
                self.engine.log(f"🧪 Shadow 자산 동기화 스킵: {market} (파싱 가능한 잔고 없음)", 'WARN')
                return
            shadow.assets = parsed_assets
            self.engine.log(f"🧪 Shadow 자산 동기화 완료: {market} ({len(parsed_assets)}개 자산)", 'INFO')
        except Exception as e:
            self.engine.log(f"🧪 Shadow 자산 동기화 실패: {market} ({e})", 'WARN')

    def get_or_create(self, market: str, source_broker) -> Optional[TestBroker]:
        """Shadow TestBroker 를 반환 (캐싱 + 최초 호출 시 자산 동기화)."""
        if market in self._shadow_brokers:
            return self._shadow_brokers[market]
        if source_broker is None:
            return None

        shadow = TestBroker(
            source_broker=source_broker,
            budget=self.get_budget(market),
            payment_currency=br.get_payment_currency(self.engine.config, market),
            slippage_rate=self.get_slippage(market),
        )
        state = self.engine.trading_state
        account = state.account(market) if state is not None else {}
        if 'shadow_assets' in account:
            shadow.assets = dict(account['shadow_assets'])
        else:
            self._sync_assets_from_real(market, source_broker, shadow)
        self._shadow_brokers[market] = shadow
        self.engine.log(f"🧪 Shadow TestBroker 초기화: {market} | {shadow}", 'INFO')
        return shadow

    # ------------------------------------------------------------------
    # 미러 실행
    # ------------------------------------------------------------------

    def reset_log(self) -> None:
        self.trade_log = []

    def run_order(self, signal: Dict[str, Any], current_price: float, executed_unit: float) -> bool:
        """실주문 성공 직후 동일 방향/수량을 TestBroker 에 미러 실행한다."""
        if not self.is_enabled():
            return False

        market = signal.get('market')
        ticker = signal.get('ticker')
        action = signal.get('action', 'BUY')
        broker = self.engine._get_broker_for_market(market)
        shadow = self.get_or_create(market, broker)
        if shadow is None:
            return False

        qty = float(executed_unit or 0)
        if qty <= 0:
            return False

        if action == 'SELL':
            sellable = float(shadow.get_sellable_qty(ticker))
            if sellable <= 0:
                self.engine.log(f"🧪 Shadow skip: {ticker} 보유수량 없음", 'WARN')
                return False
            qty = min(qty, sellable)
            shadow_result = shadow.market_sell(ticker=ticker, qty=qty, price=current_price)
        else:
            shadow_result = shadow.market_buy(ticker=ticker, qty=qty, price=current_price)

        fee = shadow_result.get('fee', 0)
        success = shadow_result.get('success', False)
        self.trade_log.append({
            'timestamp': datetime.now().isoformat(),
            'market': market,
            'ticker': ticker,
            'action': action,
            'qty': qty,
            'price': current_price,
            'success': success,
            'fee': fee,
            'shadow_result': shadow_result,
        })
        status = '성공' if success else '실패'
        self.engine.log(
            f"🧪 Shadow {status}: {ticker} {action} qty={qty:.4f}, fee={fee}",
            'INFO' if success else 'WARN',
        )
        return bool(success)

    # ------------------------------------------------------------------
    # 영속화
    # ------------------------------------------------------------------

    def save_trades(self) -> None:
        """Shadow 검증 내역을 날짜별 CSV 에 누적 append."""
        if not self.trade_log:
            return
        today = datetime.now().strftime('%Y%m%d')
        csv_path = self.engine.logs_dir / f'shadow_trades_{today}.csv'
        df = pd.DataFrame([
            {k: v for k, v in t.items() if k != 'shadow_result'}
            for t in self.trade_log
        ])
        header = not csv_path.exists()
        df.to_csv(csv_path, mode='a', index=False, header=header, encoding='utf-8-sig')

