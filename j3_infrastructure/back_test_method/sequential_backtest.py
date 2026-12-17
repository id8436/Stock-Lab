"""
순차형(Sequential) 백테스트 엔진

시간순으로 캔들을 순회하면서 전략 판단과 주문 체결을 수행하는
기본 백테스트 엔진.

내부 구조:
    1. 셋업: 전략 인스턴스 생성, window_size 결정, 브로커 reset
    2. 라우팅 테이블: (market, ticker) 와 계좌명 매핑 작성
    3. 시간 루프: 모든 timestamp 순회
        a. 매수 후보 평가
        b. 매도(익절/손절) 평가
        c. 포트폴리오 스냅샷 기록
    4. 결과 집계: result_builder.build_final_result()

비어있는 데이터 / 빈 timestamp 는 result_builder.build_empty_result() 로 일관 처리.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from .result_builder import build_empty_result, build_final_result


DEFAULT_TAKE_PROFIT = 5.0
DEFAULT_STOP_LOSS = -3.0


# ======================================================================
# 헬퍼 함수
# ======================================================================

def _scalar(val):
    """pandas Series 를 스칼라로 변환."""
    return val.iloc[0] if hasattr(val, "iloc") else val


def _resolve_window_size(strategy, explicit_window_size: Optional[int]) -> int:
    """전략이 요구하는 최소 데이터 길이를 결정."""
    if explicit_window_size is not None:
        return explicit_window_size

    if hasattr(strategy, "get_required_data_length"):
        try:
            return max(int(strategy.get_required_data_length()), 1)
        except Exception:
            pass

    return 1


def _ensure_test_brokers(
    test_brokers: Optional[Dict[str, Any]],
    test_broker_factory: Optional[Callable[[], Dict[str, Any]]],
) -> Dict[str, Any]:
    """test_brokers 보장. 없으면 factory 호출, 있으면 reset."""
    if test_brokers is None:
        if test_broker_factory is None:
            raise ValueError("test_brokers 또는 test_broker_factory 중 하나는 필요합니다.")
        return test_broker_factory()

    for tb in test_brokers.values():
        tb.reset()
    return test_brokers


def _build_routing_tables(
    accounts: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[Tuple[str, str], str], Dict[Tuple[str, str], str]]:
    """(market, ticker) -> 계좌명 라우팅 (매수용, 매도용)."""
    buy_ticker_to_acc: Dict[Tuple[str, str], str] = {}
    sell_ticker_to_acc: Dict[Tuple[str, str], str] = {}
    for acc_name, acc in accounts.items():
        market = acc["market"]
        for ticker in acc.get("buy_watch_tickers", []):
            buy_ticker_to_acc[(market, ticker)] = acc_name
        for ticker in (acc.get("sell_watch_tickers") or acc.get("buy_watch_tickers", [])):
            sell_ticker_to_acc[(market, ticker)] = acc_name
    return buy_ticker_to_acc, sell_ticker_to_acc


def _make_last_close_fn(all_data: Dict[Tuple[str, str], Any]):
    """(market, ticker) -> 마지막 종가."""
    def _last_close(market: str, ticker: str) -> float:
        df = all_data.get((market, ticker))
        if df is None or df.empty:
            return 0
        return _scalar(df.iloc[-1]["Close"])
    return _last_close


# ======================================================================
# 매수/매도/스냅샷
# ======================================================================

def _try_buy(
    *,
    ts,
    market: str,
    ticker: str,
    price: float,
    hist,
    buy_acc_name: str,
    test_brokers: Dict[str, Any],
    accounts: Dict[str, Dict[str, Any]],
    holdings: Dict,
    trades: List[Dict[str, Any]],
    strategy,
    verbose: bool,
) -> None:
    """1개 종목에 대한 매수 시도."""
    if buy_acc_name not in test_brokers:
        return

    tb = test_brokers[buy_acc_name]
    if tb.get_cash() <= 0:
        return

    # 계좌별 최대 보유 종목 수 제한
    acc_cfg = accounts.get(buy_acc_name, {})
    max_holdings_raw = acc_cfg.get("max_holdings", None)
    try:
        max_holdings = int(max_holdings_raw) if max_holdings_raw is not None else None
    except Exception:
        max_holdings = None

    if max_holdings is not None:
        open_positions = sum(
            1 for (owner, _), h in holdings.items()
            if owner == buy_acc_name and h.get("quantity", 0) > 0
        )
        if open_positions >= max_holdings:
            return

    try:
        sig = strategy.do_process(data_df=hist)
        if not sig.is_buy():
            return

        pos = strategy.calculate_position(sig, tb.get_cash(), price)
        if not (0 < pos.amount <= tb.get_cash()):
            return

        result = tb.market_buy(ticker=ticker, qty=pos.quantity, price=price)
        if not result.get("success"):
            return

        holdings[(buy_acc_name, ticker)] = {
            "quantity": pos.quantity,
            "avg_price": price,
            "buy_time": ts,
            "market": market,
        }
        trades.append({
            "time": ts,
            "account": buy_acc_name,
            "market": market,
            "ticker": ticker,
            "action": "BUY",
            "price": price,
            "quantity": pos.quantity,
            "cost": result["cost"],
            "fee": result["fee"],
            "cash_after": tb.get_cash(),
            "ratio": pos.ratio,
            "confidence": sig.confidence,
        })
        if verbose:
            print(
                f"    BUY  [{buy_acc_name}] {ticker} @ {price:.2f} x "
                f"{pos.quantity:.4f} = {result['cost']:,.0f}원 "
                f"(수수료 {result['fee']:,.0f}원)"
            )
    except Exception as e:
        if verbose:
            print(f"    WARN [{buy_acc_name}] {ticker}: {e}")


def _try_sell(
    *,
    ts,
    market: str,
    ticker: str,
    price: float,
    sell_acc_name: str,
    test_brokers: Dict[str, Any],
    holdings: Dict,
    trades: List[Dict[str, Any]],
    take_profit: float,
    stop_loss: float,
    verbose: bool,
) -> None:
    """1개 종목에 대한 매도 시도 (익절/손절 트리거)."""
    if sell_acc_name not in test_brokers:
        return

    tb = test_brokers[sell_acc_name]
    h = holdings.get((sell_acc_name, ticker))
    if h is None:
        return

    pnl = (price / h["avg_price"] - 1) * 100
    if not (pnl >= take_profit or pnl <= stop_loss):
        return

    result = tb.market_sell(ticker=ticker, qty=h["quantity"], price=price)
    if not result.get("success"):
        return

    del holdings[(sell_acc_name, ticker)]
    trades.append({
        "time": ts,
        "account": sell_acc_name,
        "market": market,
        "ticker": ticker,
        "action": "SELL",
        "price": price,
        "quantity": h["quantity"],
        "revenue": result["revenue"],
        "fee": result["fee"],
        "profit_rate": pnl,
        "cash_after": tb.get_cash(),
    })
    if verbose:
        sign = "WIN " if pnl >= 0 else "LOSS"
        print(
            f"    {sign} [{sell_acc_name}] {ticker} @ {price:.2f}  "
            f"{pnl:+.2f}% (수수료 {result['fee']:,.0f}원)"
        )


def _snapshot_portfolio(
    ts,
    test_brokers: Dict[str, Any],
    holdings: Dict,
    all_data: Dict[Tuple[str, str], Any],
    portfolio_history: List[Dict[str, Any]],
) -> None:
    """현재 시점 포트폴리오 스냅샷 추가."""
    account_cash_map = {name: float(tb.get_cash()) for name, tb in test_brokers.items()}
    account_holdings_map = {name: 0.0 for name in test_brokers.keys()}

    for (owner, ticker), h in holdings.items():
        data_key = (h["market"], ticker)
        if data_key in all_data and ts in all_data[data_key].index:
            account_holdings_map[owner] = account_holdings_map.get(owner, 0.0) + (
                h["quantity"] * _scalar(all_data[data_key].loc[ts, "Close"])
            )

    account_total_map = {
        name: account_cash_map.get(name, 0.0) + account_holdings_map.get(name, 0.0)
        for name in test_brokers.keys()
    }

    portfolio_history.append({
        "time": ts,
        "cash": account_cash_map,
        "holdings": sum(account_holdings_map.values()),
        "total": sum(account_cash_map.values()) + sum(account_holdings_map.values()),
        "per_account_cash": account_cash_map,
        "per_account_holdings": account_holdings_map,
        "per_account_total": account_total_map,
    })


# ======================================================================
# 메인 엔진
# ======================================================================

def run_backtest(
    all_data: Dict[Tuple[str, str], Any],
    strategy_params: Dict[str, Any],
    strategy_factory: Callable[..., Any],
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Optional[Dict[str, Any]] = None,
    test_broker_factory: Optional[Callable[[], Dict[str, Any]]] = None,
    verbose: bool = True,
    window_size: Optional[int] = None,
    take_profit: float = DEFAULT_TAKE_PROFIT,
    stop_loss: float = DEFAULT_STOP_LOSS,
):
    """계좌별 독립 순차 백테스트 실행.

    Args:
        all_data: {(market, ticker): DataFrame} OHLCV 데이터
        strategy_params: 전략 파라미터 dict
        strategy_factory: 전��� 클래스/팩토리 (예: FusedStrategy)
        accounts: 계좌 설정 dict
        test_brokers: 외부 주입 {계좌명: TestBroker}. None이면 factory 사용
        test_broker_factory: test_brokers 미지정 시 사용할 생성 함수
        verbose: 상세 로그 출력 여부
        window_size: 강제 최소 데이터 길이 (None=전략 자동)
        take_profit: 익절 % (양수)
        stop_loss: 손절 % (음수)

    Returns:
        result_builder 모듈 docstring 참고. 표준 결과 dict.
    """
    # 1. 셋업
    strategy = strategy_factory(**strategy_params)
    window_size = _resolve_window_size(strategy, window_size)
    test_brokers = _ensure_test_brokers(test_brokers, test_broker_factory)

    # 2. 데이터 검증 (조기 반환)
    if not all_data:
        return build_empty_result(accounts, test_brokers, window_size)

    all_ts = sorted({ts for df in all_data.values() for ts in df.index})
    if not all_ts:
        return build_empty_result(accounts, test_brokers, window_size)

    if verbose:
        print(f"period {all_ts[0]} ~ {all_ts[-1]}  ({len(all_ts):,} timestamps)")

    # 3. 라우팅 테이블
    buy_ticker_to_acc, sell_ticker_to_acc = _build_routing_tables(accounts)

    # 4. 시간 루프
    holdings: Dict = {}
    trades: List[Dict[str, Any]] = []
    portfolio_history: List[Dict[str, Any]] = []

    for idx, ts in enumerate(all_ts):
        if verbose and idx % 1000 == 0:
            print(f"  진행: {idx:,}/{len(all_ts):,}")

        for (market, ticker), full_df in all_data.items():
            if ts not in full_df.index:
                continue

            hist = full_df[full_df.index <= ts]
            if len(hist) < window_size:
                continue

            buy_acc_name = buy_ticker_to_acc.get((market, ticker))
            sell_acc_name = sell_ticker_to_acc.get((market, ticker))

            if buy_acc_name is None and sell_acc_name is None:
                continue

            price = _scalar(full_df.loc[ts, "Close"])

            if buy_acc_name and (buy_acc_name, ticker) not in holdings:
                _try_buy(
                    ts=ts, market=market, ticker=ticker, price=price,
                    hist=hist, buy_acc_name=buy_acc_name,
                    test_brokers=test_brokers, accounts=accounts,
                    holdings=holdings, trades=trades,
                    strategy=strategy, verbose=verbose,
                )
            elif sell_acc_name and (sell_acc_name, ticker) in holdings:
                _try_sell(
                    ts=ts, market=market, ticker=ticker, price=price,
                    sell_acc_name=sell_acc_name,
                    test_brokers=test_brokers,
                    holdings=holdings, trades=trades,
                    take_profit=take_profit, stop_loss=stop_loss,
                    verbose=verbose,
                )

        _snapshot_portfolio(ts, test_brokers, holdings, all_data, portfolio_history)

    # 5. 결과 집계
    last_close = _make_last_close_fn(all_data)
    return build_final_result(
        accounts=accounts,
        test_brokers=test_brokers,
        holdings=holdings,
        trades=trades,
        portfolio_history=portfolio_history,
        last_close_fn=last_close,
        window_size=window_size,
    )
