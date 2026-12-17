"""백테스트 결과 dict 표준 스키마 빌더.

`sequential_backtest.run_backtest()` 와 `walk_forward_backtest.run_walk_forward_backtest()`
모두 동일한 결과 스키마를 반환하도록 보장하기 위한 공용 빌더.

스키마 (모든 백테스트 메서드 공통)
----------------------------------
{
    'total_init': float,                     # 전체 초기 자본 (모든 통화 단순 합)
    'total_final': float,                    # 청산되지 않은 현금 합계
    'total_unrealized': float,               # 미실현 평가금
    'total_final_with_unrealized': float,    # total_final + total_unrealized
    'total_return': float,                   # 전체 수익률 (%)
    'mixed_currency': bool,                  # 통화가 2개 이상이면 True
    'total_fees': float,                     # 전체 수수료 합
    'open_positions': int,                   # 미청산 포지션 수
    'per_account': {                         # 계좌별 결과
        '계좌명': {
            'market': str,
            'payment_currency': str,
            'max_holdings': int|None,
            'buy_watch_tickers': list[str],
            'sell_watch_tickers': list[str],
            'initial': float,
            'final_cash': float,
            'unrealized': float,
            'final': float,
            'return': float,                 # %
            'trades': int,
            'win_rate': float,               # %
            'avg_profit': float,             # %
            'total_fees': float,
            'open_positions': int,
        },
        ...
    },
    'by_currency': {
        'total_init':  {'KRW': ..., 'USD': ...},
        'total_final': {'KRW': ..., 'USD': ...},
        'total_unrealized': {...},
        'total_final_with_unrealized': {...},
        'total_return': {...},               # 통화별 수익률 (%)
    },
    'trades': list[dict],                    # 모든 거래 (action='BUY'|'SELL')
    'portfolio_history': list[dict],         # 시점별 포트폴리오 스냅샷
    'win_rate': float,                       # %
    'avg_profit': float,                     # %
    'window_size': int,                      # 전략 워밍업 길이
}
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional


def calc_return_pct(initial: float, final: float) -> float:
    """초기값이 0인 경우를 안전하게 처리한 수익률(%) 계산."""
    if initial == 0:
        return 0.0
    return round((final / initial - 1) * 100, 10)


def build_init_by_currency(
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Optional[Dict[str, Any]],
) -> Dict[str, float]:
    """계좌 설정을 통화별 초기 예산으로 합산."""
    init_by_currency: Dict[str, float] = {}
    for acc_name, acc in accounts.items():
        tb = test_brokers.get(acc_name) if test_brokers else None
        ccy = (
            getattr(tb, 'payment_currency', acc.get('payment_currency', 'KRW'))
            if tb
            else acc.get('payment_currency', 'KRW')
        )
        init_by_currency[ccy] = init_by_currency.get(ccy, 0.0) + float(acc.get('budget', 0.0))
    return init_by_currency


def build_empty_result(
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Dict[str, Any],
    window_size: int,
) -> Dict[str, Any]:
    """데이터가 비어 있을 때의 안전 기본 결과.

    거래는 발생하지 않은 상태이며, 현금은 broker에서 직접 ��회한다.
    """
    init_by_currency = build_init_by_currency(accounts, test_brokers)
    total_init = sum(acc['budget'] for acc in accounts.values())

    final_by_currency: Dict[str, float] = {}
    if test_brokers:
        for tb in test_brokers.values():
            if tb is None:
                continue
            ccy = getattr(tb, 'payment_currency', 'KRW')
            final_by_currency[ccy] = final_by_currency.get(ccy, 0.0) + float(tb.get_cash())

    total_final = sum(final_by_currency.values())
    return_by_currency = {
        ccy: calc_return_pct(init_by_currency.get(ccy, 0.0), final_by_currency.get(ccy, 0.0))
        for ccy in init_by_currency.keys()
    }

    return {
        'total_init': total_init,
        'total_final': total_final,
        'total_unrealized': 0,
        'total_final_with_unrealized': total_final,
        'total_return': 0,
        'mixed_currency': len(init_by_currency) > 1,
        'total_fees': 0,
        'open_positions': 0,
        'per_account': {},
        'by_currency': {
            'total_init': init_by_currency,
            'total_final': final_by_currency,
            'total_unrealized': {ccy: 0.0 for ccy in init_by_currency.keys()},
            'total_final_with_unrealized': final_by_currency,
            'total_return': return_by_currency,
        },
        'trades': [],
        'portfolio_history': [],
        'win_rate': 0,
        'avg_profit': 0,
        'window_size': window_size,
    }


def aggregate_by_currency(
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Dict[str, Any],
    holdings: Dict,
    last_close_fn,
    init_by_currency: Dict[str, float],
):
    """계좌별 통화 분류로 (final_by_currency, unrealized_by_currency, final_with_unrealized_by_currency, return_by_currency) 반환."""
    final_by_currency: Dict[str, float] = {}
    unrealized_by_currency: Dict[str, float] = {}

    for acc_name, acc in accounts.items():
        tb = test_brokers.get(acc_name)
        final_cash = tb.get_cash() if tb else 0
        ccy = (
            getattr(tb, 'payment_currency', acc.get('payment_currency', 'KRW'))
            if tb
            else acc.get('payment_currency', 'KRW')
        )
        account_unrealized = sum(
            h['quantity'] * last_close_fn(h['market'], ticker)
            for (owner, ticker), h in holdings.items()
            if owner == acc_name
        )
        final_by_currency[ccy] = final_by_currency.get(ccy, 0.0) + float(final_cash)
        unrealized_by_currency[ccy] = unrealized_by_currency.get(ccy, 0.0) + float(account_unrealized)

    final_with_unrealized_by_currency = {
        ccy: final_by_currency.get(ccy, 0.0) + unrealized_by_currency.get(ccy, 0.0)
        for ccy in init_by_currency.keys()
    }
    return_by_currency = {
        ccy: calc_return_pct(init_by_currency.get(ccy, 0.0), final_with_unrealized_by_currency.get(ccy, 0.0))
        for ccy in init_by_currency.keys()
    }
    return final_by_currency, unrealized_by_currency, final_with_unrealized_by_currency, return_by_currency


def build_per_account(
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Dict[str, Any],
    holdings: Dict,
    trades: List[Dict[str, Any]],
    last_close_fn,
) -> Dict[str, Any]:
    """계좌별 통계 dict 생성."""
    per_account: Dict[str, Any] = {}
    sells = [t for t in trades if t.get('action') == 'SELL']

    for acc_name, acc in accounts.items():
        tb = test_brokers.get(acc_name)
        final_cash = tb.get_cash() if tb else 0
        ccy = (
            getattr(tb, 'payment_currency', acc.get('payment_currency', 'KRW'))
            if tb
            else acc.get('payment_currency', 'KRW')
        )
        account_unrealized = sum(
            h['quantity'] * last_close_fn(h['market'], ticker)
            for (owner, ticker), h in holdings.items()
            if owner == acc_name
        )
        a_trades = [t for t in trades if t.get('account') == acc_name]
        a_sells = [t for t in sells if t.get('account') == acc_name]
        a_wins = [t for t in a_sells if t.get('profit_rate', 0) > 0]
        a_fees = sum(t.get('fee', 0) for t in a_trades)
        a_avg_profit = (sum(t.get('profit_rate', 0) for t in a_sells) / len(a_sells)) if a_sells else 0
        a_open_positions = sum(
            1 for (owner, _), h in holdings.items()
            if owner == acc_name and h.get('quantity', 0) > 0
        )
        buy_watch = acc.get('buy_watch_tickers', [])
        sell_watch = acc.get('sell_watch_tickers') or buy_watch

        per_account[acc_name] = {
            'market': acc['market'],
            'payment_currency': ccy,
            'max_holdings': acc.get('max_holdings', None),
            'buy_watch_tickers': buy_watch,
            'sell_watch_tickers': sell_watch,
            'initial': acc['budget'],
            'final_cash': final_cash,
            'unrealized': account_unrealized,
            'final': final_cash + account_unrealized,
            'return': calc_return_pct(float(acc['budget']), float(final_cash + account_unrealized)),
            'trades': len(a_trades),
            'win_rate': (len(a_wins) / len(a_sells) * 100) if a_sells else 0,
            'avg_profit': a_avg_profit,
            'total_fees': a_fees,
            'open_positions': a_open_positions,
        }
    return per_account


def build_final_result(
    accounts: Dict[str, Dict[str, Any]],
    test_brokers: Dict[str, Any],
    holdings: Dict,
    trades: List[Dict[str, Any]],
    portfolio_history: List[Dict[str, Any]],
    last_close_fn,
    window_size: int,
) -> Dict[str, Any]:
    """모든 계산이 끝난 뒤 ��준 결과 dict 빌드."""
    init_by_currency = build_init_by_currency(accounts, test_brokers)
    total_init = sum(acc['budget'] for acc in accounts.values())

    total_unrealized = sum(
        h['quantity'] * last_close_fn(h['market'], ticker)
        for (_, ticker), h in holdings.items()
    )
    total_final = sum(tb.get_cash() for tb in test_brokers.values())

    sells = [t for t in trades if t.get('action') == 'SELL']
    wins = [t for t in sells if t.get('profit_rate', 0) > 0]
    total_fees = sum(t.get('fee', 0) for t in trades)

    per_account = build_per_account(accounts, test_brokers, holdings, trades, last_close_fn)
    (
        final_by_currency,
        unrealized_by_currency,
        final_with_unrealized_by_currency,
        return_by_currency,
    ) = aggregate_by_currency(accounts, test_brokers, holdings, last_close_fn, init_by_currency)

    total_final_with_unrealized = total_final + total_unrealized

    return {
        'total_init': total_init,
        'total_final': total_final,
        'total_unrealized': total_unrealized,
        'total_final_with_unrealized': total_final_with_unrealized,
        'total_return': calc_return_pct(total_init, total_final_with_unrealized),
        'mixed_currency': len(init_by_currency) > 1,
        'total_fees': total_fees,
        'open_positions': len(holdings),
        'per_account': per_account,
        'by_currency': {
            'total_init': init_by_currency,
            'total_final': final_by_currency,
            'total_unrealized': unrealized_by_currency,
            'total_final_with_unrealized': final_with_unrealized_by_currency,
            'total_return': return_by_currency,
        },
        'trades': trades,
        'portfolio_history': portfolio_history,
        'win_rate': (len(wins) / len(sells) * 100) if sells else 0,
        'avg_profit': (sum(t['profit_rate'] for t in sells) / len(sells)) if sells else 0,
        'window_size': window_size,
    }

