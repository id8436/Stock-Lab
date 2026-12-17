"""
실거래 엔진 (재구성됨, 2026-05-01)

j1~j4의 기존 모듈을 재사용하여 실거래를 수행합니다.
중복 없이 기존 인프라를 최대한 활용합니다.

----------------------------------------------------------------------
TradingEngine 메서드 인덱스
----------------------------------------------------------------------

[Section 1] 초기화 + 마켓/브로커 조회 (캐시)
    __init__, _get_broker_for_market

[Section 2] broker_resolver / shadow_manager / order_router 위임
    _to_float, _get_first_existing_column            -> broker_resolver
    _get_payment_currency, _get_market_profile       -> broker_resolver
    _build_shadow_assets_from_balance, _find_balance_qty -> broker_resolver
    _is_shadow_enabled, _pre_init_shadow_brokers     -> shadow_manager
    _get_shadow_budget, _get_shadow_slippage         -> shadow_manager
    _sync_shadow_assets_from_real, _get_shadow_broker, _run_shadow_order -> shadow_manager
    _save_shadow_trades                              -> shadow_manager
    execute_orders, _execute_single_order            -> order_router

[Section 3] 로깅
    log

[Section 4] 데이터 수집
    collect_data

[Section 5] 신호 생성 (전략 호출)
    generate_signals
    _run_strategy, _get_strategy_instance, _run_strategy_v2
    _convert_signal_to_order, _resolve_buy_quantity, _get_min_required_candles

[Section 6] 신호 필터링
    filter_signals
    _get_sellable_qty_for_signal

[Section 7] 일일 리셋 / 보유 비용 추적 / 안전점검
    _reset_daily_if_needed, _update_holding_cost, _check_safety
    _get_current_holdings, _get_current_holdings_by_market

[Section 8] 거래 영속화
    _save_trades

분해 이력 (Phase 3, Cycle C3-C5)
- 기존: 1038줄 단일 클래스 (9개 책임)
- 현재: ~600줄 본체 + 3개 컴포넌트 (broker_resolver / shadow_manager / order_router)
- 외부 공개 시그니처 변경 0 (collect_data / generate_signals / filter_signals / execute_orders / log)
- 호환성을 위해 옛 _underscore 메서드는 thin wrapper 로 유지
----------------------------------------------------------------------
"""
import pandas as pd
from datetime import datetime
from pathlib import Path

from j2_strategies.decision.base.signal import Signal

from . import broker_resolver as _br
from .shadow_manager import ShadowManager
from .order_router import OrderRouter
from .rebalance_manager import RebalanceManager
from .trading_state import TradingState


class TradingEngine:
    """
    실거래 통합 엔진

    j1의 데이터 수집/주문 실행 기능을 재사용하고,
    j2의 전략 로직을 활용합니다.
    """

    # ==================================================================
    # Section 1: 초기화 + 마켓/브로커 조회
    # ==================================================================

    def __init__(self, config):
        """
        Args:
            config: trading_config 모듈 (broker_match 함수 필수)
        """
        self.config = config
        self.logs_dir = Path(getattr(config, 'LOG_DIR', Path(__file__).parent.parent / 'phase03_logs'))
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        # 시장별 브로커 캐시
        self._brokers = {}
        self._strategy_instance = None
        self._strategy_key = None

        # 거래 추적
        self.daily_trades = []
        self.daily_loss = 0.0
        self._holding_cost = {}   # {ticker: {'qty': float, 'avg_price': float}}
        self._today_date = None
        state_dir = getattr(config, 'TRADING_STATE_DIR', None)
        self.trading_state = (
            TradingState(state_dir, config.EXECUTION_MODE, config.MARKET_PROFILES)
            if state_dir is not None else None
        )

        # 컴포넌트 (composition)
        self.shadow = ShadowManager(self)
        self.order_router = OrderRouter(self)
        self.rebalance = RebalanceManager(self)

        # Shadow 브로커 선행 초기화 (실계좌 잔고 동기화 포함)
        if self.shadow.is_enabled() and self.trading_state is None:
            self.shadow.pre_init()

    def restore_trading_state(self):
        state = self.trading_state
        if state is None:
            return
        state.load()
        self._today_date = datetime.now().date()
        today = self._today_date.isoformat()
        self.daily_trades = []
        self.daily_loss = 0.0
        self._holding_cost = {}
        self.rebalance.restore_account_state()
        for market in state.account_ids:
            account = state.account(market)
            daily = account.get('daily', {})
            if daily.get('date') == today:
                self.daily_trades.extend(daily['trades'])
                self.daily_loss += daily['loss']
            for ticker, cost in account.get('holding_cost', {}).items():
                self._holding_cost[market, ticker] = cost
            if 'shadow_assets' in account and market in self.shadow._shadow_brokers:
                self.shadow._shadow_brokers[market].assets = dict(account['shadow_assets'])

    def record_trade(self, market, ticker, action, unit, price, *, order_id=None):
        trade = {'ticker': ticker, 'action': action, 'unit': unit, 'price': price}
        if order_id is not None:
            trade['order_id'] = str(order_id)
        self.daily_trades.append(trade)
        previous_loss = self.daily_loss
        self._update_holding_cost(ticker, action, unit, price, market=market)
        state = self.trading_state
        if state is None:
            return
        account = state.account(market)
        today = self._today_date.isoformat()
        daily = account.get('daily', {})
        if daily.get('date') != today:
            daily = account['daily'] = {'date': today, 'trades': [], 'loss': 0.0}
        daily['trades'].append(trade)
        daily['loss'] += self.daily_loss - previous_loss
        account['holding_cost'] = {
            symbol: cost for (cost_market, symbol), cost in self._holding_cost.items() if cost_market == market
        }
        if self.config.EXECUTION_MODE == 'paper' and market in self.shadow._shadow_brokers:
            account['shadow_assets'] = dict(self.shadow._shadow_brokers[market].assets)
        state.save()

    def _get_broker_for_market(self, market):
        """시장별 브로커 가져오기 (캐싱)."""
        if market not in self._brokers:
            self._brokers[market] = self.config.broker_match(market)
        return self._brokers[market]

    # ==================================================================
    # Section 2: broker_resolver / shadow_manager / order_router 위임
    # ==================================================================
    # 외부 / 내부 호출자 호환을 위해 옛 _underscore 메서드 시그니처 유지.
    # 실제 구현은 모두 컴포넌트로 위임.

    # --- broker_resolver -------------------------------------------------

    @staticmethod
    def _to_float(value, default=0.0):
        return _br.to_float(value, default)

    @staticmethod
    def _get_first_existing_column(df, candidates):
        return _br.get_first_existing_column(df, candidates)

    def _get_payment_currency(self, market):
        return _br.get_payment_currency(self.config, market)

    def _get_market_profile(self, market):
        return _br.get_market_profile(self.config, market)

    def _build_shadow_assets_from_balance(self, balance_df, payment_currency):
        return _br.build_assets_from_balance(balance_df, payment_currency)

    def _find_balance_qty(self, balance_df, ticker):
        return _br.find_balance_qty(balance_df, ticker)

    # --- shadow_manager --------------------------------------------------

    @property
    def _shadow_brokers(self):
        """레거시 접근용 (직접 dict 참조 코드가 남아 있을 수 있음)."""
        return self.shadow._shadow_brokers

    @property
    def shadow_trade_log(self):
        return self.shadow.trade_log

    @shadow_trade_log.setter
    def shadow_trade_log(self, value):
        self.shadow.trade_log = value

    def _is_shadow_enabled(self):
        return self.shadow.is_enabled()

    def _pre_init_shadow_brokers(self):
        return self.shadow.pre_init()

    def _get_shadow_budget(self, market):
        return self.shadow.get_budget(market)

    def _get_shadow_slippage(self, market):
        return self.shadow.get_slippage(market)

    def _sync_shadow_assets_from_real(self, market, source_broker, shadow):
        return self.shadow._sync_assets_from_real(market, source_broker, shadow)

    def _get_shadow_broker(self, market, source_broker):
        return self.shadow.get_or_create(market, source_broker)

    def _run_shadow_order(self, signal, current_price, executed_unit):
        return self.shadow.run_order(signal, current_price, executed_unit)

    def _save_shadow_trades(self, shadow_trades=None):
        # 인자는 호환용 (현재는 shadow.trade_log 를 직접 사용)
        return self.shadow.save_trades()

    # --- order_router ----------------------------------------------------

    def execute_orders(self, signals, dry_run=False):
        """주문 실행 (외부 진입점). 분기 로직은 OrderRouter 에 위임."""
        return self.order_router.execute(signals, dry_run)

    def generate_rebalance_signals(self, market_data, *, use_shadow=False):
        """현재 잔고와 가격으로 포트폴리오 리밸런싱 주문을 계산."""
        return self.rebalance.generate_signals(market_data, use_shadow=use_shadow)

    def _execute_single_order(self, signal, dry_run):
        return self.order_router._execute_single(signal, dry_run)


    # ==================================================================
    # Section 3: 로깅
    # ==================================================================

    def log(self, message, level='INFO'):
        """로그 출력 및 저장"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_message = f"[{timestamp}] [{level}] {message}"

        if self.config.VERBOSE:
            try:
                print(log_message)
            except UnicodeEncodeError:
                # Windows cp949 등 이모지 미지원 콘솔 대응
                print(log_message.encode('utf-8', errors='replace').decode('utf-8', errors='replace'))

        if self.config.LOG_TO_FILE:
            log_file = self.logs_dir / 'trading.log'
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(log_message + '\n')

    # ==================================================================
    # Section 4: 데이터 수집
    # ==================================================================

    def collect_data(self, tickers_by_market):
        """
        시장 데이터 수집

        Args:
            tickers_by_market: dict {market: [ticker, ...]}

        Returns:
            dict: {ticker: {'raw': df, 'market': str}}
        """
        market_data = {}

        total_tickers = sum(len(t) for t in tickers_by_market.values())
        self.log(f" 데이터 수집 시작: {total_tickers}개 종목")

        for market, tickers in tickers_by_market.items():
            broker = self._get_broker_for_market(market)
            if broker is None:
                self.log(f"  ✗ {market}: 브로커 없음", 'WARN')
                continue

            for ticker in tickers:
                try:
                    df = broker.get_minute_candles(
                        ticker=ticker,
                        timeframe=self.config.INTERVAL,
                        count=self.config.CANDLES_COUNT,
                        payment_currency=self._get_payment_currency(market),
                    )

                    if df is not None and not df.empty:
                        market_data[ticker] = {'raw': df, 'market': market}
                        self.log(f"  ✓ {ticker}: {len(df)}개 캔들", 'INFO')
                    else:
                        self.log(f"  ✗ {ticker}: 데이터 없음", 'WARN')

                except Exception as e:
                    self.log(f"  ✗ {ticker}: {e}", 'ERROR')

        return market_data

    # ==================================================================
    # Section 5: 신호 생성 (전략 호출)
    # ==================================================================

    def generate_signals(self, market_data):
        """
        시그널 생성 (j2 전략 재사용)

        Args:
            market_data: {ticker: {'raw': df, 'market': str}}

        Returns:
            list: 시그널 리스트 (매수/매도 구분)
        """
        signals = []
        params = self.config.STRATEGY_PARAMS
        strategy = self._get_strategy_instance(params)

        self.log(f" 시그널 생성 시작: {len(market_data)}개 종목")

        for ticker, data in market_data.items():
            try:
                df = data['raw']
                market = data['market']

                max_need = self._get_min_required_candles(params)
                if len(df) < max_need:
                    self.log(f"  ✗ {ticker}: 데이터 부족", 'WARN')
                    continue

                action, target_price, quantity = self._run_strategy(df, params, strategy)

                if action == 'BUY':
                    signal = {
                        'ticker': ticker,
                        'market': market,
                        'action': 'BUY',
                        'timestamp': datetime.now().isoformat(),
                        'target_price': float(target_price),
                        'quantity': float(quantity),
                        'params': params.copy(),
                    }
                    signals.append(signal)
                    self.log(
                        f"  ✓ {ticker}: 매수 시그널 (목표: {target_price:.0f}, 수량: {quantity:.4f})",
                        'INFO',
                    )

                elif action == 'SELL':
                    sell_qty = quantity if quantity > 0 else 'ALL'
                    signal = {
                        'ticker': ticker,
                        'market': market,
                        'action': 'SELL',
                        'timestamp': datetime.now().isoformat(),
                        'target_price': 0,
                        'quantity': sell_qty,
                        'params': params.copy(),
                    }
                    signals.append(signal)
                    qty_str = "전량" if sell_qty == 'ALL' else f"{sell_qty:.4f}"
                    self.log(f"  ✓ {ticker}: 매도 시그널 (수량: {qty_str})", 'INFO')

            except Exception as e:
                self.log(f"  ✗ {ticker}: {e}", 'ERROR')

        return signals

    def _run_strategy(self, data_df, params, strategy=None):
        """전략 로직 실행. STRATEGY_CLASS Signal 표준 우선, 없으면 STRATEGY_LOGIC 레거시 fallback."""
        if strategy is not None:
            return self._run_strategy_v2(strategy, data_df, params)

        if not hasattr(self.config, 'STRATEGY_LOGIC') or not callable(self.config.STRATEGY_LOGIC):
            raise ValueError("config에 STRATEGY_LOGIC 함수가 정의되어 있지 않습니다.")

        return self.config.STRATEGY_LOGIC(data_df, **params)

    def _get_strategy_instance(self, params):
        """전략 인스턴스 캐시 반환 (STRATEGY_CLASS 표준 경로)."""
        strategy_class = getattr(self.config, 'STRATEGY_CLASS', None)
        if strategy_class is None:
            return None

        key = (id(strategy_class), tuple(sorted(params.items())))
        if self._strategy_instance is not None and self._strategy_key == key:
            return self._strategy_instance

        if isinstance(strategy_class, type):
            instance = strategy_class(**params)
        else:
            # 이미 생성된 전략 인스턴스를 그대로 사용할 수 있게 지원
            instance = strategy_class

        if not hasattr(instance, 'generate_signal'):
            raise ValueError("STRATEGY_CLASS는 generate_signal 메서드를 가진 전략이어야 합니다.")

        self._strategy_instance = instance
        self._strategy_key = key
        return instance

    def _run_strategy_v2(self, strategy, data_df, params):
        """j2 Signal 표준 전략 실행 후 j5 주문 포맷으로 변환."""
        if hasattr(strategy, 'generate_signal'):
            signal = strategy.generate_signal(data_df)
        elif hasattr(strategy, 'do_process'):
            # j3 조합 전략(FusedStrategy) 호환
            signal = strategy.do_process(data_df)
        else:
            raise TypeError("전략은 generate_signal 또는 do_process 메서드를 제공해야 합니다.")

        if signal is None:
            return None, 0, 0.0
        if not isinstance(signal, Signal):
            raise TypeError("전략 generate_signal은 j2_strategies.base.signal.Signal을 반환해야 합니다.")

        return self._convert_signal_to_order(signal=signal, data_df=data_df, params=params)

    def _convert_signal_to_order(self, signal, data_df, params):
        """Signal 객체를 (action, target_price, quantity) 주문 계약으로 변환."""
        if signal.is_hold():
            return None, 0, 0.0

        if signal.is_sell():
            metadata_qty = (signal.metadata or {}).get('quantity') if isinstance(signal.metadata, dict) else None
            qty = float(metadata_qty) if metadata_qty is not None else 0.0
            return 'SELL', 0, qty

        if not signal.is_buy():
            return None, 0, 0.0

        current_price = float(data_df['Close'].iloc[-1])
        target_price = signal.target_price
        if target_price is None:
            take_profit = params.get('take_profit_percent', 5.0)
            target_price = current_price * (1 + take_profit / 100.0)

        quantity = self._resolve_buy_quantity(signal=signal, current_price=current_price)
        if quantity <= 0:
            return None, 0, 0.0

        return 'BUY', float(target_price), float(quantity)

    def _resolve_buy_quantity(self, signal, current_price):
        """매수 수량 산정: Signal metadata 우선, 없으면 POSITION_SIZER 사용."""
        if isinstance(signal.metadata, dict):
            metadata_qty = signal.metadata.get('quantity')
            if metadata_qty is not None:
                try:
                    qty = float(metadata_qty)
                    if qty > 0:
                        return qty
                except Exception:
                    pass

        sizer = getattr(self.config, 'POSITION_SIZER', None)
        if sizer is not None and hasattr(sizer, 'calculate'):
            position = sizer.calculate(
                signal_confidence=float(getattr(signal, 'confidence', 0.0) or 0.0),
                available_cash=float(getattr(self.config, 'MAX_ORDER_AMOUNT', 0)),
                current_price=float(current_price),
            )
            return float(getattr(position, 'quantity', 0.0) or 0.0)

        return 0.0

    def _get_min_required_candles(self, params):
        """전략별 최소 캔들 수 계산."""
        strategy = self._get_strategy_instance(params)
        if strategy is not None and hasattr(strategy, 'get_required_data_length'):
            try:
                required = int(strategy.get_required_data_length())
                if required > 0:
                    return required
            except Exception:
                pass

        if hasattr(self.config, 'MIN_REQUIRED_CANDLES'):
            return int(self.config.MIN_REQUIRED_CANDLES)

        candidates = []
        for key in (
            'param1', 'param2',
            'ema_long', 'ema_short', 'signal_period',
            'macd_slow', 'macd_fast', 'macd_signal',
            'lookback', 'macd_confirm_periods',
        ):
            value = params.get(key)
            if isinstance(value, (int, float)):
                candidates.append(int(value))

        if candidates:
            return max(candidates) + 1

        return int(getattr(self.config, 'CANDLES_COUNT', 0) or 0)

    # ==================================================================
    # Section 6: 신호 필터링
    # ==================================================================

    def _get_sellable_qty_for_signal(self, market, ticker):
        """시장/종목 기준 매도가능 수량을 조회한다. 실패 시 0 반환."""
        broker = self._get_broker_for_market(market)
        if broker is None:
            return 0.0

        # 브로커 전용 API가 있으면 우선 사용
        if hasattr(broker, 'get_sellable_qty'):
            try:
                return max(0.0, _br.to_float(broker.get_sellable_qty(ticker), 0.0))
            except Exception:
                pass

        # 공통 잔고 파싱 fallback
        try:
            return _br.find_balance_qty(broker.get_balance(), ticker)
        except Exception:
            return 0.0

    def filter_signals(self, signals):
        """시그널 필터링 - 매수/매도 구분."""
        if not signals:
            return []

        buy_signals = [s for s in signals if s.get('action') == 'BUY']
        raw_sell_signals = [s for s in signals if s.get('action') == 'SELL']

        # 실행 전 SELL ALL 사전검증: 보유/매도가능 수량이 0이면 과경고 방지를 위해 제외
        sell_signals = []
        for signal in raw_sell_signals:
            ticker = signal.get('ticker')
            market = signal.get('market')
            qty = signal.get('quantity')
            sellable_qty = self._get_sellable_qty_for_signal(market, ticker)

            if qty == 'ALL':
                if sellable_qty <= 0:
                    self.log(f"  ℹ️ {ticker}: 보유/매도가능 수량 없음 -> 매도 신호 제외", 'INFO')
                    continue
                sell_signals.append(signal)
                continue

            try:
                req_qty = float(qty)
            except Exception:
                req_qty = 0.0

            if req_qty <= 0:
                self.log(f"  ℹ️ {ticker}: 매도 수량 비정상({qty}) -> 매도 신호 제외", 'INFO')
                continue
            if sellable_qty <= 0:
                self.log(f"  ℹ️ {ticker}: 매도가능 수량 없음 -> 매도 신호 제외", 'INFO')
                continue

            if req_qty > sellable_qty:
                adjusted = signal.copy()
                adjusted['quantity'] = float(sellable_qty)
                self.log(
                    f"  ℹ️ {ticker}: 매도 수량 {req_qty:.4f} -> {sellable_qty:.4f}로 보정",
                    'INFO',
                )
                sell_signals.append(adjusted)
            else:
                sell_signals.append(signal)

        # 매도 신호는 필터링 없이 모두 실행
        filtered_signals = list(sell_signals)

        # 매수 신호 필터링 (시장별/전역 최대 보유 종목 수 확인)
        if buy_signals:
            max_by_market = getattr(self.config, 'MAX_HOLDINGS_BY_MARKET', None)
            has_profile_limit = any(
                isinstance(self._get_market_profile(s.get('market')), dict)
                and self._get_market_profile(s.get('market')).get('max_holdings') is not None
                for s in buy_signals
            )
            use_market_limits = has_profile_limit or (isinstance(max_by_market, dict) and bool(max_by_market))

            if use_market_limits:
                current_holdings_by_market = self._get_current_holdings_by_market()
                grouped_buy = {}
                for s in buy_signals:
                    grouped_buy.setdefault(s.get('market'), []).append(s)

                filtered_buy_signals = []
                for market, market_buys in grouped_buy.items():
                    profile = self._get_market_profile(market)
                    if isinstance(profile, dict) and profile.get('max_holdings') is not None:
                        market_limit = int(profile.get('max_holdings'))
                    else:
                        market_limit = int(
                            max_by_market.get(market, getattr(self.config, 'MAX_HOLDINGS', len(market_buys)))
                        )
                    current_count = len(current_holdings_by_market.get(market, set()))
                    max_new = market_limit - current_count

                    if max_new <= 0:
                        self.log(
                            f"⚠️ [{market}] 최대 보유 종목 도달 ({market_limit}개) - 매수 신호 무시",
                            'WARN',
                        )
                        continue

                    if len(market_buys) > max_new:
                        self.log(f"  [{market}] 매수 필터링: {len(market_buys)}개 → {max_new}개", 'INFO')
                        market_buys = sorted(market_buys, key=lambda x: x['quantity'], reverse=True)[:max_new]
                    filtered_buy_signals.extend(market_buys)

                filtered_signals.extend(filtered_buy_signals)
            else:
                current_holdings = self._get_current_holdings()
                max_new = self.config.MAX_HOLDINGS - len(current_holdings)

                if max_new <= 0:
                    self.log(
                        f"⚠️ 최대 보유 종목 도달 ({self.config.MAX_HOLDINGS}개) - 매수 신호 무시",
                        'WARN',
                    )
                else:
                    if len(buy_signals) > max_new:
                        self.log(f"  매수 필터링: {len(buy_signals)}개 → {max_new}개", 'INFO')
                        buy_signals = sorted(buy_signals, key=lambda x: x['quantity'], reverse=True)[:max_new]
                    filtered_signals.extend(buy_signals)

        self.log(
            f" 필터링 결과: 매수 {len([s for s in filtered_signals if s.get('action')=='BUY'])}개, "
            f"매도 {len([s for s in filtered_signals if s.get('action')=='SELL'])}개"
        )

        return filtered_signals

    # ==================================================================
    # Section 7: 일일 리셋 / 보유 비용 추적 / 안전점검
    # ==================================================================

    def _reset_daily_if_needed(self):
        """날짜가 바뀌면 일일 카운터(거래 횟수·누적 손실)를 초기화한다."""
        today = datetime.now().date()
        if self._today_date != today:
            self._today_date = today
            self.daily_trades = []
            self.daily_loss = 0.0
            if self.trading_state is None:
                self._holding_cost = {}
            self.log(f" 일일 카운터 초기화 ({today})", 'INFO')

    def _update_holding_cost(self, ticker: str, action: str, qty: float, price: float, *, market=None):
        """
        보유 평균단가를 관리하고, SELL 시 실현 손익을 계산하여 daily_loss에 반영한다.

        BUY  -> 가중평균 단가 갱신
        SELL -> (sell_price - avg_price) * qty 를 계산, 손실이면 daily_loss 적립
        """
        qty = float(qty)
        price = float(price)
        if qty <= 0 or price <= 0:
            return
        key = (market, ticker)

        if action == 'BUY':
            if key in self._holding_cost:
                prev = self._holding_cost[key]
                total_qty = prev['qty'] + qty
                total_cost = prev['qty'] * prev['avg_price'] + qty * price
                self._holding_cost[key] = {'qty': total_qty, 'avg_price': total_cost / total_qty}
            else:
                self._holding_cost[key] = {'qty': qty, 'avg_price': price}

        elif action == 'SELL':
            if key in self._holding_cost:
                avg_price = self._holding_cost[key]['avg_price']
                pnl = (price - avg_price) * qty
                if pnl < 0:
                    loss = abs(pnl)
                    self.daily_loss += loss
                    self.log(
                        f"   {ticker}: 실현 손실 {loss:,.0f}원 "
                        f"(매도가 {price:,.0f} / 평균 {avg_price:,.0f}) | "
                        f"누적 일손실 {self.daily_loss:,.0f}원",
                        'WARN',
                    )
                remaining_qty = self._holding_cost[key]['qty'] - qty
                if remaining_qty <= 1e-8:
                    del self._holding_cost[key]
                else:
                    self._holding_cost[key]['qty'] = remaining_qty

    def _check_safety(self):
        """안전장치 확인."""
        if len(self.daily_trades) >= self.config.MAX_TRADES_PER_DAY:
            self.log(
                f"⚠️ 일일 최대 거래 횟수 도달: {len(self.daily_trades)}/{self.config.MAX_TRADES_PER_DAY}회",
                'WARN',
            )
            return False

        if self.daily_loss >= self.config.MAX_DAILY_LOSS:
            self.log(
                f"⚠️ 일일 최대 손실액 도달: {self.daily_loss:,.0f}/{self.config.MAX_DAILY_LOSS:,.0f}원",
                'WARN',
            )
            return False

        # 긴급 손절율 (EMERGENCY_STOP_LOSS_RATE) 체크
        emergency_rate = getattr(self.config, 'EMERGENCY_STOP_LOSS_RATE', None)
        if emergency_rate and float(emergency_rate) > 0:
            max_order = float(getattr(self.config, 'MAX_ORDER_AMOUNT', 0) or 0)
            max_holdings = float(getattr(self.config, 'MAX_HOLDINGS', 1) or 1)
            reference_capital = max_order * max_holdings
            if reference_capital > 0:
                loss_rate = self.daily_loss / reference_capital
                threshold = reference_capital * float(emergency_rate)
                if loss_rate >= float(emergency_rate):
                    self.log(
                        f" 긴급 손절 발동: 일손실 {self.daily_loss:,.0f}원 "
                        f">= 기준 {threshold:,.0f}원 "
                        f"(손실율 {loss_rate*100:.2f}% / 한도 {float(emergency_rate)*100:.1f}%)",
                        'ERROR',
                    )
                    return False

        return True

    def _get_current_holdings(self):
        """현재 보유 종목 조회 (시장별 브로커 잔고 API 사용)."""
        holdings = set()
        holdings_by_market = self._get_current_holdings_by_market()
        for market_holdings in holdings_by_market.values():
            holdings.update(market_holdings)
        return list(holdings)

    def _get_current_holdings_by_market(self):
        """현재 보유 종목 조회 (시장별 set)."""
        holdings_by_market = {}

        for market in self.config.tickers_block.keys():
            try:
                broker = self._get_broker_for_market(market)
                if broker is None:
                    continue

                balance_df = broker.get_balance()
                if balance_df is None or balance_df.empty:
                    continue

                code_col = _br.get_first_existing_column(
                    balance_df, ['종목코드', '통화', 'currency', 'symbol', 'ticker']
                )
                qty_col = _br.get_first_existing_column(
                    balance_df,
                    ['사용가능', '사용가능수량', '주문가능수량', 'available', '보유수량', 'quantity', 'qty'],
                )
                if code_col is None or qty_col is None:
                    continue

                # 전체 보유 종목 기준으로 집계 (관심종목 필터 미적용)
                payment_currency = self._get_payment_currency(market)
                market_holdings = set()
                for _, row in balance_df.iterrows():
                    code = str(row.get(code_col, '')).strip()
                    quantity = _br.to_float(row.get(qty_col, 0), 0)
                    if not code or quantity <= 0:
                        continue
                    if code == payment_currency:
                        continue
                    market_holdings.add(code)
                holdings_by_market[market] = market_holdings

            except Exception as e:
                self.log(f"잔고 조회 실패 ({market}): {e}", 'ERROR')

        return holdings_by_market

    # ==================================================================
    # Section 8: 거래 영속화
    # ==================================================================

    def _save_trades(self, trades):
        """거래 내역을 날짜별 단일 CSV에 누적 append."""
        today = datetime.now().strftime('%Y%m%d')
        csv_path = self.logs_dir / f'trades_{today}.csv'
        df = pd.DataFrame(trades)
        header = not csv_path.exists()
        df.to_csv(csv_path, mode='a', index=False, header=header, encoding='utf-8-sig')
