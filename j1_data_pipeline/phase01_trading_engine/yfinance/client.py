"""
YFinance 기반 해외주식 브로커 클라이언트.

BrokerBase를 구현하며, KIS 해외주식 API가 제공하지 않는
과거 분봉 데이터(최대 60일, 1m/2m/5m/15m/30m/60m)를 조회합니다.

사용 예:
    from j1_data_pipeline.phase01_trading_engine.yfinance.client import YFinanceBroker
    broker = YFinanceBroker()
    df = broker.get_minute_candles('AAPL', timeframe='1m',
                                   from_date='2026-03-01 09:30:00',
                                   to_date='2026-03-31 16:00:00')

yfinance 분봉 제한:
    - 1m  : 최근 7일
    - 2m  : 최근 60일
    - 5m  : 최근 60일
    - 15m : 최근 60일
    - 30m : 최근 60일
    - 60m : 최근 730일
"""

import re
import warnings
from typing import Dict, Any, Optional

import pandas as pd
import yfinance as yf

from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase


def _make_session(verify_ssl: bool = True):
    """yfinance용 세션 생성. SSL 우회 옵션 포함.

    최신 yfinance는 curl_cffi 세션을 요구합니다.
    SSL 우회가 필요한 환경(학교망 등)은 verify=False로 설정합니다.
    """
    try:
        from curl_cffi.requests import Session as CurlSession
        import warnings, urllib3
        if not verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            warnings.filterwarnings('ignore', message='Unverified HTTPS request')
        # curl_cffi는 verify 파라미터를 지원함
        session = CurlSession(verify=verify_ssl)
        return session
    except ImportError:
        # curl_cffi 없으면 일반 requests 세션으로 fallback
        import requests, warnings, urllib3
        session = requests.Session()
        session.verify = verify_ssl
        if not verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            warnings.filterwarnings('ignore', message='Unverified HTTPS request')
        return session

# yfinance interval 지원 목록
_SUPPORTED_INTERVALS = {'1m', '2m', '5m', '15m', '30m', '60m', '90m',
                        '1h', '1d', '5d', '1wk', '1mo', '3mo'}

# timeframe 문자열 → yfinance interval 변환 테이블
_TF_MAP = {
    1: '1m', 2: '2m', 5: '5m', 15: '15m',
    30: '30m', 60: '60m', 90: '90m',
}


def _to_yf_interval(timeframe: str) -> str:
    """'1m', '5m', '60m' 등의 문자열을 yfinance interval로 변환."""
    tf = timeframe.strip().lower()
    if tf in _SUPPORTED_INTERVALS:
        return tf
    m = re.match(r'(\d+)', tf)
    if m:
        minutes = int(m.group(1))
        return _TF_MAP.get(minutes, '1m')
    return '1m'


class YFinanceBroker(BrokerBase):
    """Yahoo Finance 기반 해외주식 데이터 브로커.

    분봉 조회 전용 브로커입니다. 주문/잔고 기능은 NotImplementedError를 발생시킵니다.
    KIS 해외 API가 커버하지 못하는 과거 분봉 수집에 활용하세요.

    Args:
        market: 시장명 (표시용, 기능 영향 없음)
    """

    def __init__(self, market: str = 'NASDAQ', verify_ssl: bool = True, **kwargs):
        self.market = market.upper()
        self._verify_ssl = verify_ssl
        self._session = _make_session(verify_ssl)
        super().__init__(
            commission_rate=kwargs.get('commission_rate', 0.0),
            flat_fee=kwargs.get('flat_fee', 0),
            minimum_fee=kwargs.get('minimum_fee', 0),
            minimum_order=kwargs.get('minimum_order', 0),
        )

    # ── BrokerBase 필수: 거래 관련 (미지원) ──────────────────────────────

    def connect(self):
        """YFinance는 별도 인증 불필요."""
        return True

    def get_balance(self) -> pd.DataFrame:
        raise NotImplementedError("YFinanceBroker는 잔고 조회를 지원하지 않습니다.")

    def market_buy(self, ticker: str, qty: float) -> Dict[str, Any]:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    def market_sell(self, ticker: str, qty: float) -> Dict[str, Any]:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    def get_sellable_qty(self, ticker: str) -> int:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    def cancel_order(self, order_id: str) -> bool:
        raise NotImplementedError("YFinanceBroker는 주문 기능을 지원하지 않습니다.")

    # ── BrokerBase 필수: 조회 ────────────────────────────────────────────

    def _ticker(self, symbol: str):
        """세션 포함 Ticker 객체 반환. 세션 오류 시 세션 없이 fallback."""
        try:
            return yf.Ticker(symbol, session=self._session)
        except Exception:
            return yf.Ticker(symbol)

    def get_ticker_info(self, ticker: str, **kwargs) -> Dict[str, Any]:
        """종목 현재가 정보 조회 (BrokerBase 규약 형식)."""
        try:
            t = self._ticker(ticker)
            info = t.fast_info
            closing = getattr(info, 'last_price', None) or 0.0
            return {
                'data': {
                    'closing_price': str(closing),
                    'opening_price': str(getattr(info, 'open', '0')),
                    'high_price':    str(getattr(info, 'day_high', '0')),
                    'low_price':     str(getattr(info, 'day_low',  '0')),
                    'volume':        str(getattr(info, 'three_month_average_volume', '0')),
                    'currency':      getattr(info, 'currency', 'USD'),
                }
            }
        except Exception as e:
            print(f"[YFinance] {ticker} 현재가 조회 실패: {e}")
            return {'data': {'closing_price': '0'}}

    def get_minute_candles(self, ticker: str, timeframe: str = '1m',
                           count: int = 100,
                           from_date: str = None,
                           to_date: str = None,
                           **kwargs) -> pd.DataFrame:
        """분봉 데이터 조회.

        Args:
            ticker    : 종목 심볼 (AAPL 등)
            timeframe : '1m', '5m', '15m', '30m', '60m'
            count     : from_date 미지정 시 최근 N개
            from_date : 'YYYY-MM-DD HH:MM:SS' 또는 'YYYY-MM-DD'
            to_date   : 'YYYY-MM-DD HH:MM:SS' 또는 'YYYY-MM-DD'

        Returns:
            DataFrame (columns: Open, High, Low, Close, Volume, datetime index)

        yfinance 제약:
            - 1m  : 최근 7일 이내만 가능
            - 2m~30m : 최근 60일 이내
            - 60m : 최근 730일 이내
        """
        interval = _to_yf_interval(timeframe)

        for attempt in range(3):
            try:
                return self._fetch(ticker, interval, count, from_date, to_date)
            except Exception as e:
                msg = str(e)
                if 'Too Many Requests' in msg or 'Rate limit' in msg.lower():
                    wait = 10 * (attempt + 1)
                    print(f"[YFinance] Rate limit → {wait}초 대기 후 재시도 ({attempt+1}/3)")
                    import time; time.sleep(wait)
                else:
                    print(f"[YFinance] {ticker} 분봉 조회 실패: {e}")
                    return pd.DataFrame()
        print(f"[YFinance] {ticker} Rate limit 재시도 초과 → 빈 DataFrame 반환")
        return pd.DataFrame()

    def _fetch(self, ticker: str, interval: str, count: int,
               from_date: str, to_date: str) -> pd.DataFrame:
        """실제 yfinance 다운로드 로직."""
        if from_date:
            start = pd.Timestamp(from_date)
            end = pd.Timestamp(to_date) if to_date else pd.Timestamp.now()
            # yfinance download는 날짜 문자열만 안정적으로 처리함
            df = yf.download(
                ticker,
                interval=interval,
                start=start.strftime('%Y-%m-%d'),
                end=(end + pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
                prepost=False,
                auto_adjust=True,
                progress=False,
            )
        else:
            period = _calc_period(interval, count)
            df = yf.download(
                ticker,
                interval=interval,
                period=period,
                prepost=False,
                auto_adjust=True,
                progress=False,
            )

        if df.empty:
            print(f"[YFinance] {ticker} 분봉 데이터 없음 (interval={interval})")
            return pd.DataFrame()

        # yf.download multi-level columns 처리
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df = _normalize_df(df)

        if not from_date and count:
            df = df.tail(count)

        return df


# ── 내부 헬퍼 ────────────────────────────────────────────────────────────

def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """yfinance 출력을 BrokerBase OHLCV 규약 형식으로 정규화."""
    df = df.copy()

    # 컬럼 통일
    rename_map = {}
    for col in df.columns:
        col_lower = col.lower()
        if col_lower == 'open':   rename_map[col] = 'Open'
        elif col_lower == 'high': rename_map[col] = 'High'
        elif col_lower == 'low':  rename_map[col] = 'Low'
        elif col_lower == 'close': rename_map[col] = 'Close'
        elif col_lower == 'volume': rename_map[col] = 'Volume'
    df.rename(columns=rename_map, inplace=True)

    # 필요 컬럼만 추출
    cols = [c for c in ['Open', 'High', 'Low', 'Close', 'Volume'] if c in df.columns]
    df = df[cols]

    # 인덱스 → datetime (tz 제거)
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_convert('Asia/Seoul').tz_localize(None)

    df.index.name = 'Time'
    df.sort_index(inplace=True)
    return df


def _calc_period(interval: str, count: int) -> str:
    """count 개수를 커버하기에 충분한 yfinance period 문자열 반환."""
    # 하루에 약 몇 분봉인지 계산 (미국장 기준 6.5시간 = 390분)
    m = re.match(r'(\d+)', interval)
    minutes_per_bar = int(m.group(1)) if m else 1
    bars_per_day = max(1, 390 // minutes_per_bar)
    days_needed = max(1, -(-count // bars_per_day) + 2)  # ceiling division + 여유

    # yfinance period 단위 선택
    if interval == '1m':
        days_needed = min(days_needed, 7)
        days_needed = max(days_needed, 2)   # 최솟값 2일
        return f'{days_needed}d'
    elif interval in ('2m', '5m', '15m', '30m'):
        days_needed = min(days_needed, 59)
        days_needed = max(days_needed, 5)   # 최솟값 5일
        return f'{days_needed}d'
    elif interval in ('60m', '90m', '1h'):
        days_needed = min(days_needed, 729)
        days_needed = max(days_needed, 7)   # 최솟값 7일
        return f'{days_needed}d'
    else:
        return 'max'


if __name__ == '__main__':
    broker = YFinanceBroker(verify_ssl=False)  # 학교 환경: verify_ssl=False
    df = broker.get_minute_candles('AAPL', timeframe='5m', count=50)
    print(df)













