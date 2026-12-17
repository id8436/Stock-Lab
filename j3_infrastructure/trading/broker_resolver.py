"""브로커 / 잔고 파싱 헬퍼 (TradingEngine 분해 1단계).

목적
----
`TradingEngine` 의 read-only 헬퍼 메서드들을 모듈 함수로 추출하여,
TradingEngine 의 책임을 줄이고 단위 테스트 가능성을 높인다.

마이그레이션 정책
-----------------
- 본 모듈은 **신규**. 본체 `trading_engine.py` 는 아직 수정하지 않음.
- 다음 사이클에서 TradingEngine 의 동일 메서드들을 본 모듈로 위임하도록 변경.
  (호환성을 위해 wrapper 메서드는 유지)
- 모든 함수는 **순수** (state-free) 또는 **config-only** (캐시 미사용).

함수 목록
---------
순수 헬퍼:
    get_first_existing_column(df, candidates) -> str|None
    to_float(value, default=0.0) -> float

Config 조회:
    get_market_profile(config, market) -> dict
    get_payment_currency(config, market) -> str

잔고 파싱:
    build_assets_from_balance(balance_df, payment_currency) -> dict
    find_balance_qty(balance_df, ticker) -> float
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

import pandas as pd


# ----------------------------------------------------------------------
# 순수 헬퍼
# ----------------------------------------------------------------------

def get_first_existing_column(df: pd.DataFrame, candidates: Iterable[str]) -> Optional[str]:
    """후보 컬럼명 중 DataFrame 에 존재하는 첫 번째 컬럼명을 반환."""
    for col in candidates:
        if col in df.columns:
            return col
    return None


def to_float(value: Any, default: float = 0.0) -> float:
    """문자열 콤마/공백을 안전하게 제거하고 float 변환. 실패 시 default."""
    try:
        if value is None:
            return float(default)
        return float(str(value).replace(',', '').strip())
    except Exception:
        return float(default)


# ----------------------------------------------------------------------
# Config 조회 (state-free, config 객체만 의존)
# ----------------------------------------------------------------------

def get_market_profile(config: Any, market: str) -> dict:
    """config.MARKET_PROFILES[market] 조회. 없으면 빈 dict."""
    profiles = getattr(config, 'MARKET_PROFILES', None)
    if isinstance(profiles, dict):
        p = profiles.get(market)
        if isinstance(p, dict):
            return p
    return {}


def get_payment_currency(config: Any, market: str) -> str:
    """Resolve currency from the selected account, then legacy profile fallbacks."""
    profile = get_market_profile(config, market)
    profile_currency = profile.get('payment_currency')
    if isinstance(profile_currency, str) and profile_currency:
        return profile_currency
    account_id = profile.get('account_id') if isinstance(profile, dict) else None
    if isinstance(account_id, str) and account_id:
        from j0_config.infrastructure.runtime_config import get_account_config

        account = get_account_config(account_id)
        currency = account.get('payment_currency')
        if currency:
            return str(currency)
    market_currency = getattr(config, 'MARKET_PAYMENT_CURRENCY', None)
    if isinstance(market_currency, dict):
        return market_currency.get(market, getattr(config, 'PAYMENT_CURRENCY', 'KRW'))
    return getattr(config, 'PAYMENT_CURRENCY', 'KRW')


# ----------------------------------------------------------------------
# 잔고 DataFrame 파싱
# ----------------------------------------------------------------------

# 잔고 DataFrame 의 컬럼명 후보 (KIS / Bithumb / 영문 등 다양한 broker 대응)
_BALANCE_CODE_COLUMNS = ('통화', 'currency', '종목코드', 'symbol', 'ticker')
_BALANCE_QTY_COLUMNS = (
    '사용가능', '사용가능수량', '주문가능수량', 'available',
    '보유수량', 'quantity', 'qty',
)


def build_assets_from_balance(balance_df: Optional[pd.DataFrame], payment_currency: str) -> dict:
    """브로커 잔고 DataFrame 을 TestBroker assets dict ({code: qty}) 로 변환.

    - 컬럼 자동 탐지 (한글/영문, KIS/Bithumb 호환)
    - 수량 0 이하는 제외
    - payment_currency 키가 없으면 0.0 으로 보장
    """
    if balance_df is None or balance_df.empty:
        return {}

    code_col = get_first_existing_column(balance_df, _BALANCE_CODE_COLUMNS)
    qty_col = get_first_existing_column(balance_df, _BALANCE_QTY_COLUMNS)
    if code_col is None or qty_col is None:
        return {}

    assets: dict = {}
    for _, row in balance_df.iterrows():
        code = str(row.get(code_col, '')).strip()
        if not code:
            continue
        qty = to_float(row.get(qty_col, 0), 0.0)
        if qty <= 0:
            continue
        assets[code] = qty

    if payment_currency not in assets:
        assets[payment_currency] = 0.0

    return assets


def find_balance_qty(balance_df: Optional[pd.DataFrame], ticker: str) -> float:
    """잔고 DataFrame 에서 특정 ticker 의 가능 수량 (>=0) 을 반환. 없으면 0.0."""
    if balance_df is None or balance_df.empty:
        return 0.0

    # find_balance_qty 는 종목코드 우선 (currency 보다 ticker 매칭이 핵심)
    code_col = get_first_existing_column(
        balance_df, ('종목코드', '통화', 'currency', 'symbol', 'ticker')
    )
    qty_col = get_first_existing_column(balance_df, _BALANCE_QTY_COLUMNS)
    if code_col is None or qty_col is None:
        return 0.0

    code_series = balance_df[code_col].astype(str).str.strip()
    row = balance_df[code_series == str(ticker).strip()]
    if row.empty:
        return 0.0
    return max(0.0, to_float(row[qty_col].iloc[0], 0.0))

