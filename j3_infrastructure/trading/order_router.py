"""주문 라우터 (TradingEngine 분해 3단계).

책임
----
- TradingEngine 의 `execute_orders` / `_execute_single_order` /
  핵심 주문 실행 흐름을 본 클래스로 모은다.
- 브로커 타입과 무관하게 공통 broker 인터페이스로 주문을 실행한다.
- 실주문 성공 후 ShadowManager 에 미러 실행 위임.

설계
----
TradingEngine 과 강결합 (config / log / broker 캐시 / daily_trades / 안전점검 /
보유원가 추적 / shadow / 거래 영속화) 이므로 engine 참조를 보유한다.

향후 확장
---------
- 새 거래소 추가 시 `_execute_<market>` 패턴이 늘어나면 BrokerExecutor 추상 인터페이스
  + registry 패턴으로 한 번 더 분리 가능 (Cycle C6).
"""
from __future__ import annotations

from typing import Any, Dict, List

from . import broker_resolver as br


class OrderRouter:
    def __init__(self, engine):
        self.engine = engine

    # ------------------------------------------------------------------
    # 진입점
    # ------------------------------------------------------------------

    def execute(self, signals: List[Dict[str, Any]], dry_run: bool = False) -> List[Dict[str, Any]]:
        """주문 실행 (외부 호출용 진입점)."""
        engine = self.engine
        mode = 'DRY-RUN' if dry_run else 'LIVE'
        engine._reset_daily_if_needed()
        engine.log(
            f" 주문 실행 [{mode}]: {len(signals)}개 (오늘 거래: {len(engine.daily_trades)}회)"
        )

        if not signals:
            engine.log("  ⚠️ 실행할 시그널이 없습니다.", 'WARN')
            return []

        results: List[Dict[str, Any]] = []
        engine.shadow.reset_log()

        for signal in signals:
            if not engine._check_safety():
                engine.log(" 안전장치 발동: 거래 중지", 'ERROR')
                break

            try:
                result = self._execute_single(signal, dry_run)
            except ValueError as e:
                # 수량 부족 등 예상된 에러 - 경고로 처리
                engine.log(f"  ⚠️ {signal['ticker']}: {e}", 'WARN')
                continue
            except Exception as e:
                engine.log(f"  ✗ {signal['ticker']}: {e}", 'ERROR')
                if not dry_run and engine.trading_state is not None:
                    break
                continue

            results.append(result)
            if not result.get('success'):
                if not dry_run and engine.trading_state is not None:
                    break
                continue
            if not dry_run:
                engine.record_trade(
                    signal['market'], signal['ticker'], result['action'], result['unit'], result['price'],
                    order_id=result['result'].get('order_id'),
                )
            shadow_success = engine.shadow.run_order(
                signal=signal, current_price=result['price'], executed_unit=result['unit'],
            )
            if dry_run and engine.shadow.is_enabled():
                result['success'] = shadow_success
                if shadow_success and engine.trading_state is not None:
                    engine.record_trade(signal['market'], signal['ticker'], result['action'], result['unit'], result['price'])

        if results:
            engine._save_trades(results)
            engine.shadow.save_trades()

        return results

    # ------------------------------------------------------------------
    # 단일 주문 분기
    # ------------------------------------------------------------------

    def _execute_single(self, signal: Dict[str, Any], dry_run: bool) -> Dict[str, Any]:
        ticker = signal['ticker']
        market = signal['market']

        broker = self.engine._get_broker_for_market(market)
        if broker is None:
            raise ValueError(f"브로커 없음: {market}")

        ticker_info = broker.get_ticker_info(ticker=ticker)
        current_price = float(ticker_info['data']['closing_price'])
        return self._execute_with_broker(broker, signal, current_price, dry_run)

    # ------------------------------------------------------------------
    # KIS (주식)
    # ------------------------------------------------------------------

    def _format_unit(self, unit: float) -> str:
        if abs(unit - round(unit)) < 1e-9:
            return str(int(round(unit)))
        return f"{unit:.4f}"

    def _normalize_unit(self, broker, target_price: float, qty: float) -> float:
        if hasattr(broker, 'normalize_order'):
            _, adjusted_qty = broker.normalize_order(target_price=target_price, qty=qty)
            return float(adjusted_qty)
        return float(qty)

    def _call_market_buy(self, broker, ticker: str, unit: float):
        return broker.market_buy(ticker=ticker, qty=unit)

    def _call_market_sell(self, broker, ticker: str, unit: float):
        return broker.market_sell(ticker=ticker, qty=unit)

    def _call_limit_sell(self, broker, ticker: str, unit: float, target_price: float):
        return broker.limit_sell(ticker=ticker, qty=unit, price=target_price)

    def _execute_with_broker(self, broker, signal: Dict[str, Any], current_price: float, dry_run: bool) -> Dict[str, Any]:
        engine = self.engine
        ticker = signal['ticker']
        market = signal['market']
        action = signal.get('action', 'BUY')
        quantity = signal['quantity']
        target_price = signal.get('target_price', 0)

        if dry_run and engine.shadow.is_enabled():
            shadow = engine.shadow.get_or_create(market, broker)
            sellable_qty = shadow.get_sellable_qty(ticker) if shadow is not None else None
        else:
            sellable_qty = broker.get_sellable_qty(ticker) if hasattr(broker, 'get_sellable_qty') else None

        if action == 'SELL':
            if quantity == 'ALL':
                if sellable_qty is not None:
                    unit = float(sellable_qty)
                else:
                    balance_df = broker.get_balance()
                    if balance_df is None or balance_df.empty:
                        raise ValueError(f"보유하지 않은 종목 (잔고 조회 실패): {ticker}")
                    unit = br.find_balance_qty(balance_df, ticker)
                    if unit <= 0:
                        raise ValueError(f"보유하지 않은 종목: {ticker}")
            else:
                unit = float(quantity)
                if sellable_qty is not None and unit > float(sellable_qty):
                    engine.log(
                        f"  ⚠️ {ticker}: 매도 요청 {self._format_unit(unit)} -> "
                        f"매도가능 {self._format_unit(float(sellable_qty))}로 조정",
                        'WARN',
                    )
                    unit = float(sellable_qty)

            unit = self._normalize_unit(broker, current_price, unit)

            if unit <= 0:
                raise ValueError(
                    f"매도 가능 수량 없음: {ticker} (요청: {quantity}, 매도가능: {sellable_qty})"
                )

            if dry_run:
                engine.log(f"  [DRY-RUN] {ticker}: 매도 {self._format_unit(unit)} @ {current_price:,.0f}", 'INFO')
                return {
                    'ticker': ticker, 'market': market, 'action': 'SELL',
                    'success': True, 'dry_run': True, 'unit': unit, 'price': current_price,
                    'trade_type': signal.get('trade_type', 'STRATEGY'),
                    'reason': signal.get('reason', ''),
                }

            engine.log(f"  [LIVE] {ticker}: 시장가 매도 {self._format_unit(unit)}", 'INFO')
            if engine.trading_state is not None:
                engine.trading_state.begin_order(signal, unit)
            result = self._call_market_sell(broker, ticker, unit)

        else:  # BUY
            unit = self._normalize_unit(broker, current_price, float(quantity))
            if unit <= 0:
                raise ValueError(f"주문 수량 부족: {quantity} -> {unit} (최소 주문 단위 미충족)")

            if dry_run:
                engine.log(f"  [DRY-RUN] {ticker}: 매수 {self._format_unit(unit)} @ {current_price:,.0f}", 'INFO')
                if engine.config.AUTO_LIMIT_SELL and target_price > 0:
                    engine.log(f"  [DRY-RUN] {ticker}: 매도 예약 @ {target_price:,.0f}", 'INFO')
                return {
                    'ticker': ticker, 'market': market, 'action': 'BUY',
                    'success': True, 'dry_run': True, 'unit': unit, 'price': current_price,
                    'trade_type': signal.get('trade_type', 'STRATEGY'),
                    'reason': signal.get('reason', ''),
                }

            engine.log(f"  [LIVE] {ticker}: 시장가 매수 {self._format_unit(unit)}", 'INFO')
            if engine.trading_state is not None:
                engine.trading_state.begin_order(signal, unit)
            result = self._call_market_buy(broker, ticker, unit)

            # 자동 지정가 매도 예약
            if engine.config.AUTO_LIMIT_SELL and result.get('success') and target_price > 0:
                _, sell_unit = broker.normalize_order(target_price=target_price, qty=unit)
                engine.log(
                    f"  [LIVE] {ticker}: 지정가 매도 예약 {self._format_unit(float(sell_unit))} @ {target_price:,.0f}",
                    'INFO'
                )
                self._call_limit_sell(broker, ticker, float(sell_unit), target_price)

        success = result.get('success', False)
        if success:
            engine.log(f"  ✓ {ticker}: {action} 성공", 'INFO')
        else:
            engine.log(f"  ✗ {ticker}: {action} 실패 - {result.get('error', '알 수 없는 에러')}", 'ERROR')

        return {
            'ticker': ticker, 'market': market, 'action': action,
            'success': success, 'dry_run': False, 'unit': unit,
            'price': current_price, 'result': result,
            'trade_type': signal.get('trade_type', 'STRATEGY'),
            'reason': signal.get('reason', ''),
        }



