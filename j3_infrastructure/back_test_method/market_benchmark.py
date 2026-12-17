"""
백테스트 결과와 시장(벤치마크) 수익률 비교 유틸.

- 계좌별 감시 티커의 구간 수익률을 단순평균해 시장 수익률로 사용한다.
- 백테스트 계좌 수익률과의 차이(alpha)를 함께 계산한다.
"""
from typing import Any, Dict, List, Optional, Tuple


def _safe_scalar(value: Any) -> float:
    """pandas Series/스칼라를 안전하게 float로 변환한다."""
    if hasattr(value, "iloc"):
        value = value.iloc[0]
    return float(value)


def _calc_return_pct(initial: float, final: float) -> float:
    if initial == 0:
        return 0.0
    return (final / initial - 1.0) * 100.0


def _ticker_return(df: Any) -> float:
    """단일 티커 DataFrame의 구간 수익률(%) 계산."""
    if df is None or getattr(df, "empty", True):
        raise ValueError("empty dataframe")
    first_close = _safe_scalar(df.iloc[0]["Close"])
    last_close = _safe_scalar(df.iloc[-1]["Close"])
    return _calc_return_pct(first_close, last_close)


def build_market_return_comparison(
    all_data: Dict[Any, Any],
    accounts: Dict[str, Dict[str, Any]],
    backtest_result: Dict[str, Any],
) -> Dict[str, Any]:
    """
    시장 수익률 대비 백테스트 수익률 비교 정보를 생성한다.

    Returns:
        {
            "per_account": {
                "ACC_NAME": {
                    "market": "KOSPI",
                    "payment_currency": "KRW",
                    "strategy_return": -1.23,
                    "market_return": 2.34,
                    "alpha": -3.57,
                    "ticker_count": 2,
                    "missing_tickers": [...],
                    "ticker_returns": {"005930": 1.1, ...}
                }
            },
            "per_market": {
                "KOSPI": {
                    "market_return": 2.34,
                    "ticker_count": 4,
                    "accounts": ["ACC1", "ACC2"]
                }
            }
        }
    """
    per_account_result = backtest_result.get("per_account", {})
    comparison: Dict[str, Dict[str, Any]] = {}

    # 계좌 단위 비교
    for acc_name, acc_cfg in accounts.items():
        market = acc_cfg.get("market")
        watch = acc_cfg.get("buy_watch_tickers", []) or []
        account_result = per_account_result.get(acc_name, {})

        ticker_returns: Dict[str, float] = {}
        missing: List[str] = []
        for ticker in watch:
            key = (market, ticker)
            df = all_data.get(key)
            if df is None or getattr(df, "empty", True):
                missing.append(ticker)
                continue
            try:
                ticker_returns[ticker] = _ticker_return(df)
            except Exception:
                missing.append(ticker)

        market_return = (sum(ticker_returns.values()) / len(ticker_returns)) if ticker_returns else 0.0
        strategy_return = float(account_result.get("return", 0.0))

        comparison[acc_name] = {
            "market": market,
            "payment_currency": account_result.get("payment_currency", acc_cfg.get("payment_currency", "KRW")),
            "strategy_return": strategy_return,
            "market_return": market_return,
            "alpha": strategy_return - market_return,
            "ticker_count": len(ticker_returns),
            "missing_tickers": missing,
            "ticker_returns": ticker_returns,
        }

    # 시장 단위 집계(계좌별 시장수익률 평균)
    per_market: Dict[str, Dict[str, Any]] = {}
    for acc_name, item in comparison.items():
        market = item["market"]
        if market not in per_market:
            per_market[market] = {
                "market_return": 0.0,
                "strategy_return": 0.0,
                "alpha": 0.0,
                "account_count": 0,
                "ticker_count": 0,
                "accounts": [],
            }
        target = per_market[market]
        target["market_return"] += item["market_return"]
        target["strategy_return"] += item["strategy_return"]
        target["alpha"] += item["alpha"]
        target["account_count"] += 1
        target["ticker_count"] += item["ticker_count"]
        target["accounts"].append(acc_name)

    for market, item in per_market.items():
        count = max(int(item.get("account_count", 0)), 1)
        item["market_return"] /= count
        item["strategy_return"] /= count
        item["alpha"] /= count

    return {
        "per_account": comparison,
        "per_market": per_market,
    }

