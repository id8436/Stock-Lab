"""
KIS 해외주식 브로커 클라이언트.

BrokerBase를 완전 구현하며, 국내주식 KISBroker와 대칭적인 구조입니다.

사용 예:
    from j1_data_pipeline.phase01_trading_engine.KIS.overseas_client import KISOverseasBroker
    broker = KISOverseasBroker(market='NASDAQ')   # NASDAQ / NYSE / AMEX
"""
from typing import Dict, Any, Optional
import pandas as pd

from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import overseas_base_info as ovrs_info
from j1_data_pipeline.phase01_trading_engine.KIS.overseas_get_request import KISOverseasGetClient
from j1_data_pipeline.phase01_trading_engine.KIS.overseas_post_request import KISOverseasPostClient
from j0_config import secret
from j0_config.infrastructure.runtime_config import get_account_config


class KISOverseasBroker(BrokerBase):
    """한국투자증권 해외주식 API 브로커.

    주요 차이점(vs 국내 KISBroker):
    - 가격 단위가 USD 등 현지 통화 (소수점 2자리)
    - 수량도 소수 가능한 시장 있음 (미국 주식은 정수)
    - '시장가' TR ID 없음 → 지정가(00) + 현재가 전달로 근사

    Args:
            market     : 시장명 ('NASDAQ', 'NYSE', 'AMEX') — 생략 시 계좌 설정을 사용
            account_id : account_info.accounts의 해외주식 계좌 키
        app_key    : KIS API 앱키 (None이면 secret에서 자동 로드)
        app_secret : KIS API 시크릿 (None이면 secret에서 자동 로드)
        account_no : 계좌번호 (None이면 secret에서 자동 로드)
        commission_rate: 수수료율 (기본 0.25%)
    """

    # 해외 주식 주문 단위: USD 기준 소수점 2자리
    _DEFAULT_PRICE_UNIT_RULES = {(0, float('inf')): 2}   # 소수점 2자리
    _DEFAULT_COIN_UNIT_RULES  = {(0, float('inf')): 0}   # 주 단위 정수

    def __init__(self,
                 market: Optional[str] = None,
                 app_key: Optional[str] = None,
                 app_secret: Optional[str] = None,
                 account_no: Optional[str] = None,
                 is_paper: Optional[bool] = None,
                 commission_rate: Optional[float] = None,
                 flat_fee: float = 0,
                 minimum_fee: float = 0,
                 minimum_order: float = 0,
                 price_unit_rules: dict = None,
                 coin_unit_rules: dict = None,
                 account_id: Optional[str] = None,
                 ):
        account_config = get_account_config(account_id or "kis_overseas")
        if account_config and account_config.get("broker_type") != "kis_overseas":
            raise ValueError(f"{account_id} is not an overseas KIS account")
        configured_market = account_config.get("market")
        if market and configured_market and market.upper() != configured_market.upper():
            raise ValueError(
                f"{account_id} is configured for {configured_market}, not {market}"
            )
        self.account_id = account_id
        self.market = (market or account_config.get("market") or "NASDAQ").upper()
        # 거래소 코드 결정
        self.excd       = ovrs_info.MARKET_TO_EXCD.get(self.market, 'NAS')
        self.order_excd = ovrs_info.MARKET_TO_ORDER_EXCD.get(self.market, 'NASD')

        credentials = account_config.get("credentials", {})
        fees = account_config.get("fees", {})
        app_key = app_key if app_key is not None else (
            credentials.get("api_key") or secret.KIS_OVERSEAS_API_KEY
        )
        app_secret = app_secret if app_secret is not None else (
            credentials.get("api_secret") or secret.KIS_OVERSEAS_API_SECRET
        )
        account_no = account_no if account_no is not None else (
            account_config.get("account_number") or None
        )
        is_paper = is_paper if is_paper is not None else account_config["is_paper"]
        commission_rate = commission_rate if commission_rate is not None else fees.get("commission_rate", 0.0025)
        flat_fee = fees.get("flat_fee", flat_fee)
        minimum_fee = fees.get("minimum_fee", minimum_fee)
        minimum_order = fees.get("minimum_order", minimum_order)

        super().__init__(
            commission_rate=commission_rate,
            flat_fee=flat_fee,
            minimum_fee=minimum_fee,
            minimum_order=minimum_order,
            price_unit_rules=price_unit_rules or self._DEFAULT_PRICE_UNIT_RULES,
            coin_unit_rules=coin_unit_rules  or self._DEFAULT_COIN_UNIT_RULES,
        )

        self.token_manager = TokenManager(
            app_key=app_key, app_secret=app_secret, account_no=account_no,
            is_paper=is_paper, account_id=account_id
        )
        self.get_client  = KISOverseasGetClient(self.token_manager)
        self.post_client = KISOverseasPostClient(self.token_manager)
        self.token = self.connect()
        print(f"[해외] 모드: {'🧪 모의투자(paper, 주문 차단됨)' if self.token_manager.is_paper else '🔴 실전투자(live)'} "
              f"| 서버: {self.token_manager.base_url}")
        self._yf_broker = None  # yfinance fallback lazy-init

    # ── BrokerBase 필수 메서드 ───────────────────────────────────────────

    def connect(self):
        """API 연결 및 토큰 획득."""
        try:
            return self.token_manager.get_access_token()
        except Exception as e:
            print(f"[해외] 토큰 연결 실패: {e}")
            return False

    def get_ticker_info(self, ticker: str, **kwargs) -> Dict[str, Any]:
        """종목 현재가 정보 조회.

        Returns:
            {'data': {'closing_price': 현재가(USD), ...}} — BrokerBase 규약 형식
        """
        try:
            output = self.get_client.get_price(symbol=ticker, excd=self.excd)
            return {
                'data': {
                    'closing_price':    output.get('last',   '0'),
                    'opening_price':    output.get('open',   '0'),
                    'high_price':       output.get('high',   '0'),
                    'low_price':        output.get('low',    '0'),
                    'prev_closing_price': output.get('base', '0'),
                    'change_rate':      output.get('rate',   '0'),
                    'volume':           output.get('tvol',   '0'),
                    'currency':         'USD' if self.market in ovrs_info.US_MARKETS else '',
                }
            }
        except Exception as e:
            print(f"[해외] {ticker} 현재가 조회 실패: {e}")
            return {'data': {'closing_price': '0'}}

    def get_balance(self) -> pd.DataFrame:
        """계좌 잔고 조회 (DataFrame 반환)."""
        try:
            balance_data = self.get_client.get_balance(order_excd=self.order_excd)

            if not balance_data["holdings"]:
                print("[해외] 보유 종목 없음")
                return pd.DataFrame(columns=[
                    "종목코드", "종목명", "보유수량", "평균매입가",
                    "현재가", "평가금액", "평가손익", "손익률(%)"
                ])

            df = pd.DataFrame([
                {
                    "종목코드":  h.get("pdno",         ""),
                    "종목명":    h.get("prdt_name",    ""),
                    "보유수량":  float(h.get("ccld_qty_smtl1", h.get("hldg_qty", 0))),
                    "평균매입가": float(h.get("pchs_avg_pric", 0)),
                    "현재가":    float(h.get("now_pric2",  h.get("prpr", 0))),
                    "평가금액":  float(h.get("evlu_amt",    0)),
                    "평가손익":  float(h.get("evlu_pfls_amt", 0)),
                    "손익률(%)": float(h.get("evlu_pfls_rt",  0)),
                }
                for h in balance_data["holdings"]
            ])

            summary = balance_data.get("summary", {})
            cash_usd = float(summary.get("frcr_drwg_psbl_amt_1", 0))
            total_usd = float(summary.get("tot_evlu_pfls_amt",    0))
            print(f"\n[해외] 예수금(USD): {cash_usd:,.2f}  |  총평가금액(USD): {total_usd:,.2f}\n")
            return df

        except Exception as e:
            print(f"[해외] 잔고 조회 실패: {e}")
            return pd.DataFrame()

    def get_sellable_qty(self, ticker: str) -> int:
        """보유 수량 조회 (매도 가능 수량 근사)."""
        try:
            balance_df = self.get_balance()
            if balance_df.empty or "종목코드" not in balance_df.columns:
                return 0
            row = balance_df[balance_df["종목코드"] == ticker]
            if not row.empty:
                return int(row["보유수량"].iloc[0])
        except Exception as e:
            print(f"[해외] {ticker} 매도가능수량 조회 실패: {e}")
        return 0

    def market_buy(self, ticker: str, qty: float, price: float = 0) -> Dict[str, Any]:
        """시장가 매수 (지정가 근사 — 현재가 전달 필수).

        Args:
            ticker: 종목 심볼
            qty   : 주문 수량
            price : 현재가 (0이면 API로 자동 조회)
        """
        try:
            if price == 0:
                info = self.get_ticker_info(ticker)
                price = float(info['data']['closing_price'])
            result = self.post_client.market_buy_order(
                symbol=ticker, qty=int(qty), price=price, order_excd=self.order_excd
            )
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker, "qty": qty, "type": "market_buy",
            }
        except Exception as e:
            print(f"[해외] {ticker} 시장가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def market_sell(self, ticker: str, qty: float, price: float = 0) -> Dict[str, Any]:
        """시장가 매도 (지정가 근사)."""
        try:
            if price == 0:
                info = self.get_ticker_info(ticker)
                price = float(info['data']['closing_price'])
            result = self.post_client.market_sell_order(
                symbol=ticker, qty=int(qty), price=price, order_excd=self.order_excd
            )
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker, "qty": qty, "type": "market_sell",
            }
        except Exception as e:
            print(f"[해외] {ticker} 시장가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수."""
        try:
            result = self.post_client.limit_buy_order(
                symbol=ticker, qty=int(qty), price=price, order_excd=self.order_excd
            )
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker, "qty": qty, "price": price, "type": "limit_buy",
            }
        except Exception as e:
            print(f"[해��] {ticker} 지정가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도."""
        try:
            result = self.post_client.limit_sell_order(
                symbol=ticker, qty=int(qty), price=price, order_excd=self.order_excd
            )
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker, "qty": qty, "price": price, "type": "limit_sell",
            }
        except Exception as e:
            print(f"[해외] {ticker} 지정가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def _get_yf_broker(self, **kwargs):
        """yfinance 브로커를 필요 시점에만 생성합니다."""
        if self._yf_broker is None:
            from j1_data_pipeline.phase01_trading_engine.yfinance.client import YFinanceBroker
            verify_ssl = kwargs.get('yf_verify_ssl', kwargs.get('verify_ssl', True))
            self._yf_broker = YFinanceBroker(market=self.market, verify_ssl=verify_ssl)
        return self._yf_broker

    def _fallback_minute_candles(self, ticker: str, timeframe: str, count: int,
                                 from_date: str, to_date: str, **kwargs) -> pd.DataFrame:
        """KIS 분봉 조회 실패 시 yfinance로 fallback."""
        try:
            print(f"[해외][fallback] {ticker} KIS 분봉 한계/실패 → yfinance 시도")
            yf_broker = self._get_yf_broker(**kwargs)
            return yf_broker.get_minute_candles(
                ticker=ticker,
                timeframe=timeframe,
                count=count,
                from_date=from_date,
                to_date=to_date,
            )
        except Exception as e:
            print(f"[해외][fallback] {ticker} yfinance fallback 실패: {e}")
            return pd.DataFrame()

    def get_minute_candles(self, ticker: str, timeframe: str = '1m',
                           count: int = 120,
                           from_date: str = None,
                           to_date: str = None,
                           **kwargs) -> pd.DataFrame:
        """분봉 데이터 조회.

        Args:
            ticker   : 종목 심볼 (AAPL 등)
            timeframe: '1m', '5m', '15m', '30m', '60m' (숫자 분만 파싱)
            count    : 가져올 캔들 개수 (from_date 지정 시 무시됨)
            from_date: 'YYYY-MM-DD HH:MM:SS' 형식
            to_date  : 'YYYY-MM-DD HH:MM:SS' 형식
        """
        if timeframe.strip().lower() in {"1d", "1day", "day", "daily"}:
            try:
                return self._get_yf_broker(**kwargs).get_minute_candles(
                    ticker=ticker,
                    timeframe="1d",
                    count=count,
                    from_date=from_date,
                    to_date=to_date,
                )
            except Exception as e:
                print(f"[해외][일봉] {ticker} yfinance 조회 실패: {e}")
                return pd.DataFrame()

        # timeframe → nmin 변환
        nmin = 1
        if timeframe:
            import re
            m = re.match(r'(\d+)', timeframe)
            if m:
                nmin = int(m.group(1))

        try:
            if from_date:
                # 1) 먼저 API 현재 가용 구간(1페이지) 탐지
                window = self.get_client.get_available_window(
                    symbol=ticker, excd=self.excd, nmin=nmin
                )
                w_start = window.get('start')
                has_older_page = bool(window.get('has_older_page'))

                # 2) API 하한보다 더 과거를 요청했고, KEYB도 없어 확장이 불가하면 fallback
                if w_start is not None and pd.Timestamp(from_date) < w_start and not has_older_page:
                    print(
                        f"[해외] {ticker} 요청 시작 {from_date} 는 KIS 해외 분봉 API 가용 하한({w_start})보다 과거입니다. "
                        f"KIS 과거 확장(KEYB)이 없어 yfinance fallback으로 전환합니다."
                    )
                    return self._fallback_minute_candles(
                        ticker=ticker, timeframe=timeframe, count=count,
                        from_date=from_date, to_date=to_date, **kwargs
                    )

                df = self.get_client.get_minute_candles_range(
                    symbol=ticker, excd=self.excd,
                    from_date=from_date, to_date=to_date, nmin=nmin,
                )
                if df is None or df.empty:
                    return self._fallback_minute_candles(
                        ticker=ticker, timeframe=timeframe, count=count,
                        from_date=from_date, to_date=to_date, **kwargs
                    )
                return df
            else:
                df = self.get_client.get_minute_candles(
                    symbol=ticker, excd=self.excd,
                    nmin=nmin, nrec=min(count, 120),
                )
                if df is None or df.empty:
                    return self._fallback_minute_candles(
                        ticker=ticker, timeframe=timeframe, count=count,
                        from_date=from_date, to_date=to_date, **kwargs
                    )
                return df.tail(count) if count and len(df) > count else df
        except Exception as e:
            print(f"[해외] {ticker} 분봉 조회 실패: {e}")
            return self._fallback_minute_candles(
                ticker=ticker, timeframe=timeframe, count=count,
                from_date=from_date, to_date=to_date, **kwargs
            )

    def cancel_order(self, order_id: str) -> bool:
        """주문 취소.

        order_id 형식: "symbol:order_no:qty" (콜론 구분)
        """
        try:
            parts = order_id.split(":")
            if len(parts) < 3:
                print(f"[해외] 잘못된 order_id 형식: {order_id}")
                return False
            symbol, order_no, qty = parts[0], parts[1], int(parts[2])
            self.post_client.cancel_order(
                symbol=symbol, org_order_no=order_no,
                order_qty=qty, order_excd=self.order_excd
            )
            return True
        except Exception as e:
            print(f"[해외] 주문 취소 실패: {e}")
            return False

    def estimate_slippage(self, ticker: str) -> Optional[float]:
        """호가 스프레드 기반 슬리피지 추정."""
        try:
            output = self.get_client.get_asking_price(symbol=ticker, excd=self.excd)
            ask = float(output.get("pask1", 0))
            bid = float(output.get("pbid1", 0))
            mid = (ask + bid) / 2
            if mid > 0:
                return (ask - bid) / mid
        except Exception:
            pass
        return None


# ── 편의 alias ──────────────────────────────────────────────────────────

KISNasdaqBroker = KISOverseasBroker   # NASDAQ 기본값이므로 그대로 재사용 가능


if __name__ == "__main__":
    b = KISOverseasBroker(market="NASDAQ")
    print(b.get_ticker_info("AAPL"))
