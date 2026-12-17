"""Bithumb API 2.1.0 메인 클라이언트"""
from typing import Dict, Any, Optional
import pandas as pd
from j0_config.infrastructure.runtime_config import get_account_config
from j1_data_pipeline.phase01_trading_engine.core.base_client_frame import BrokerBase
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.bithumb_get_request import BithumbGetClient
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.bithumb_post_request import BithumbPostClient


class BithumbBroker(BrokerBase):

    # ── Bithumb 기본 주문 단위 ────────────────────────────────────────────────
    # 가격 단위: KRW 결제이므로 항상 정수
    _DEFAULT_PRICE_UNIT_RULES = {
        (0, float('inf')): 0,   # 항상 정수 (원 단위)
    }
    # 수량 단위: 코인 현재가 기준
    # 참고: https://www.bithumb.com/customer_support/info_guide/info-guide/536
    _DEFAULT_COIN_UNIT_RULES = {
        (0, 100):                0,   # ~100원짜리 코인: 정수 개
        (100, 1000):             4,   # 100~1000원: 소수점 4자리
        (1000, 10000):           4,
        (10000, 100000):         8,
        (100000, 1000000):       8,
        (1000000, float('inf')): 8,
    }

    def __init__(self,
                 api_key: Optional[str] = None,
                 api_secret: Optional[str] = None,
                 commission_rate: Optional[float] = None,
                 flat_fee: Optional[float] = None,
                 minimum_fee: Optional[float] = None,
                 minimum_order: Optional[float] = None,
                 price_unit_rules: dict = None,    # None이면 _DEFAULT_PRICE_UNIT_RULES 사용
                 coin_unit_rules: dict = None,     # None이면 _DEFAULT_COIN_UNIT_RULES 사용
                 account_id: Optional[str] = None,
                 ):
        """
        Args:
            api_key/api_secret: account_info에서 선택 계좌 기준으로 가져옵니다.
            수수료 및 최소 주문금액도 선택한 account_info 계좌에서 가져옵니다.
            price_unit_rules: 가격 단위 규칙 (None이면 Bithumb 기본값 사용)
            coin_unit_rules: 수량 단위 규칙 (None이면 Bithumb 기본값 사용)
        """
        account_config = get_account_config(account_id or "bithumb_spot")
        if account_config and account_config.get("broker_type") != "bithumb":
            raise ValueError(f"{account_id} is not a Bithumb account")
        credentials = account_config.get("credentials", {})
        fees = account_config.get("fees", {})
        api_key = api_key if api_key is not None else (
            credentials.get("api_key")
        )
        api_secret = api_secret if api_secret is not None else (
            credentials.get("api_secret")
        )
        commission_rate = commission_rate if commission_rate is not None else fees.get("commission_rate", 0.0025)
        flat_fee = flat_fee if flat_fee is not None else fees.get("flat_fee", 0)
        minimum_fee = minimum_fee if minimum_fee is not None else fees.get("minimum_fee", 0)
        minimum_order = minimum_order if minimum_order is not None else fees.get("minimum_order", 0)

        super().__init__(
            commission_rate=commission_rate,
            flat_fee=flat_fee,
            minimum_fee=minimum_fee,
            minimum_order=minimum_order,
            price_unit_rules=price_unit_rules if price_unit_rules is not None else self._DEFAULT_PRICE_UNIT_RULES,
            coin_unit_rules=coin_unit_rules  if coin_unit_rules  is not None else self._DEFAULT_COIN_UNIT_RULES,
        )

        self.api_key = api_key
        self.api_secret = api_secret
        self.last_balance_error = None

        # 인증 관리자 초기화
        self.auth_manager = AuthManager(
            api_key=self.api_key, api_secret=self.api_secret, account_id=account_id
        )

        # GET/POST 클라이언트 초기화
        self.get_client = BithumbGetClient(self.auth_manager)
        self.post_client = BithumbPostClient(self.auth_manager)

        # 연결 테스트
        self.is_connected = self.connect()

    # ========== 필수 공통 메서드 (BrokerBase 상속) ==========

    def connect(self) -> bool:
        """API 연결 테스트

        Returns:
            bool: 연결 성공 여부
        """
        try:
            # Public API로 연결 테스트 (현재가 조회)
            result = self.get_client.get_ticker("BTC", "KRW")
            if result.get('data', {}).get('trade_price') is not None:
                print("✅ Bithumb API 연결 성공")
                return True
            else:
                print("❌ Bithumb API 연결 실패")
                return False
        except Exception as e:
            print(f"❌ Bithumb API 연결 실패: {e}")
            return False

    def get_balance(self) -> pd.DataFrame:
        """계좌 잔고 조회 (DataFrame 반환)

        Returns:
            DataFrame: 보유 코인 및 원화 잔고
        """
        try:
            accounts = self.get_client.get_balance()
            if not isinstance(accounts, list):
                raise ValueError(f"예상하지 못한 잔고 응답 형식: {type(accounts).__name__}")

            holdings = []
            for account in accounts:
                currency = str(account.get("currency", "")).upper()
                if not currency:
                    continue
                available = float(account.get("balance", 0) or 0)
                in_use = float(account.get("locked", 0) or 0)
                total = available + in_use
                if total <= 0 and currency != "KRW":
                    continue

                if currency == "KRW":
                    current_price = 1.0
                    value_krw = total
                else:
                    try:
                        ticker = self.get_client.get_ticker(currency, "KRW")
                        current_price = float(ticker.get("data", {}).get("closing_price", 0))
                    except Exception:
                        current_price = 0.0
                    value_krw = total * current_price

                holdings.append({
                    "통화": currency,
                    "보유수량": total,
                    "사용가능": available,
                    "거래중": in_use,
                    "현재가": current_price,
                    "평가금액(KRW)": value_krw,
                    "평가손익": (float(account.get("avg_buy_price", 0) or 0) * total
                                if currency == "KRW" else
                                (current_price - float(account.get("avg_buy_price", 0) or 0)) * total),
                })

            # DataFrame 생성
            df = pd.DataFrame(holdings)

            if df.empty:
                print("보유 자산 없음")
                return pd.DataFrame()

            # 총 평가금액 계산
            total_value = df['평가금액(KRW)'].sum()

            print(f"\n{'=' * 80}")
            print(f"💰 총평가금액: {total_value:>15,.0f}원")
            print(f"{'=' * 80}\n")

            self.last_balance_error = None
            return df

        except Exception as e:
            self.last_balance_error = str(e)
            print(f"잔고 조회 실패: {e}")
            return pd.DataFrame()

    def market_buy(self, ticker: str, qty: float = None, units: float = None) -> Dict[str, Any]:
        """시장가 매수 주문

        Args:
            ticker: 통화 코드 (BTC, ETH 등)
            qty: 매수 수량 (표준 파라미터)
            units: 레거시 호환 파라미터 (deprecated)

        Returns:
            dict: 주문 결과
        """
        if qty is None and units is None:
            return {"success": False, "error": "qty is required"}
        qty_value = qty if qty is not None else units

        try:
            ticker_info = self.get_client.get_ticker(ticker, "KRW")
            current_price = float(ticker_info.get("data", {}).get("closing_price", 0))
            if current_price <= 0:
                raise ValueError(f"현재가 조회 실패: {ticker}")
            order_amount = int(round(float(qty_value) * current_price))
            result = self.post_client.market_buy_order(ticker, order_amount)
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "qty": qty_value,
                "units": qty_value,
                "order_amount": order_amount,
                "type": "market_buy",
                "message": result.get('message', '매수 주문 성공')
            }
        except Exception as e:
            print(f"시장가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def market_sell(self, ticker: str, qty: float = None, units: float = None) -> Dict[str, Any]:
        """시장가 매도 주문

        Args:
            ticker: 통화 코드
            qty: 매도 수량 (표준 파라미터)
            units: 레거시 호환 파라미터 (deprecated)

        Returns:
            dict: 주문 결과
        """
        if qty is None and units is None:
            return {"success": False, "error": "qty is required"}
        qty_value = qty if qty is not None else units

        try:
            result = self.post_client.market_sell_order(ticker, qty_value)
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "qty": qty_value,
                "units": qty_value,
                "type": "market_sell",
                "message": result.get('message', '매도 주문 성공')
            }
        except Exception as e:
            print(f"시장가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수 주문

        Args:
            ticker: 통화 코드
            qty: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.limit_buy_order(ticker, qty, int(price))
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "price": price,
                "qty": qty,
                "type": "limit_buy"
            }
        except Exception as e:
            print(f"지정가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도 주문

        Args:
            ticker: 통화 코드
            qty: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.limit_sell_order(ticker, qty, int(price))
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "price": price,
                "qty": qty,
                "type": "limit_sell"
            }
        except Exception as e:
            print(f"지정가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def cancel_order(self, order_id: str) -> bool:
        """주문 취소

        Args:
            order_id: 주문 ID

        Returns:
            bool: 취소 성공 여부
        """
        # Bithumb은 취소 시 ticker와 order_type이 필요하지만,
        # BrokerBase 인터페이스에서는 order_id만 받으므로
        # order_id에 정보를 포함시키거나 별도 저장이 필요
        # 여기서는 order_id를 "ticker:type:id" 형식으로 가정
        try:
            parts = order_id.split(':')
            if len(parts) == 3:
                ticker, order_type, actual_id = parts
            else:
                # 형식이 맞지 않으면 실패
                print(f"주문 취소 실패: order_id는 'ticker:type:id' 형식이어야 합니다")
                return False

            result = self.post_client.cancel_order(actual_id, ticker, order_type)
            return bool(result and result.get("order_id"))
        except Exception as e:
            print(f"주문 취소 실패: {e}")
            return False

    def get_sellable_qty(self, ticker: str) -> float:
        """매도 가능 수량 조회
        
        Args:
            ticker: 통화 코드 (BTC, ETH 등)
            
        Returns:
            float: 매도 가능 수량 (0 이상)
        """
        try:
            accounts = self.get_client.get_balance()
            account = next(
                (item for item in accounts if item.get("currency", "").upper() == ticker.upper()),
                None,
            )
            return float(account.get("balance", 0) or 0) if account else 0.0
        except Exception as e:
            print(f"매도 가능 수량 조회 실패: {e}")
            return 0.0

    def get_trading_rules(self) -> dict:
        """Bithumb API(/v1/orders/chance)에서 실제 수수료율을 조회해 거래 규칙을 반환.

        API 호출 실패 시 생성자에서 지정한 기본값으로 fallback합니다.
        """
        rules = super().get_trading_rules()
        try:
            result = self.get_client.get_account("BTC")
            bid_fee = result.get("bid_fee")
            ask_fee = result.get("ask_fee")
            fees = [float(fee) for fee in (bid_fee, ask_fee) if fee is not None]
            if fees:
                rules["commission_rate"] = max(fees)
        except Exception:
            pass  # API 실패 시 기본값 유지
        return rules

    def estimate_slippage(self, ticker: str = "BTC") -> Optional[float]:
        """호가창 스프레드로 슬리피지 추정.

        매도1호가(ask) - 매수1호가(bid) 차이를 중간가 대비 비율로 반환.

        Returns:
            float: 슬리피지 비율 (예: 0.0005 = 0.05%). 실패 시 None.
        """
        try:
            ob = self.get_orderbook(ticker)
            asks = ob.get('data', {}).get('asks', [])
            bids = ob.get('data', {}).get('bids', [])
            if asks and bids:
                best_ask = float(asks[0]['price'])
                best_bid = float(bids[0]['price'])
                mid = (best_ask + best_bid) / 2
                if mid > 0:
                    return (best_ask - best_bid) / mid
        except Exception:
            pass
        return None

    # ========== BrokerBase 필수 메서드 ==========

    def get_minute_candles(self, ticker: str, timeframe: str = "1m", count: int = 200,
                           from_date: str = None,  # "2025-09-19 20:48:00" 형태. from_date 이전 데이터는 제외
                           to_date: str = None,    # "2025-10-15 20:48:00" 형태. 조회 종료 시점
                           payment_currency: str = "KRW",
                           **kwargs  # 추가 키워드 인자 무시 (하위 호환성)
                           ) -> pd.DataFrame:
        """캔들 데이터 조회 (분봉) - BrokerBase 인터페이스

        Bithumb API는 한 번에 최대 200개 캔들만 제공하므로,
        필요시 여러 번 호출하여 데이터를 합칩니다.
        목적 시간(to_date)으로부터 과거로 거슬러올라가며 데이터 수집.

        Args:
            ticker: 통화 코드 (BTC, ETH 등)
            timeframe: 시간 프레임 (1m, 3m, 5m, 10m, 15m, 30m, 60m, 240m)
            count: 가져올 캔들 개수
            from_date: 조회 시작 날짜 (YYYY-MM-DD HH:mm:ss, 이 시간 이전 데이터는 제외)
            to_date: 조회 종료 시점 (YYYY-MM-DD HH:mm:ss, 기본값: 현재)
            payment_currency: 결제 통화 (기본값: KRW, Bithumb 전용)
            **kwargs: 추가 인자 무시

        Returns:
            DataFrame: 캔들스틱 데이터 (index.name='Time', 컬럼: Open, High, Low, Close, Volume) — AI_SPEC §3.1
        """
        if timeframe.strip().lower() in {"1d", "1day", "day", "daily"}:
            candles = self.get_client.get_daily_candlestick(
                currency=ticker,
                payment_currency=payment_currency,
                from_date=from_date,
                to_date=to_date,
            )
            return candles.tail(count) if from_date is None and count and len(candles) > count else candles

        # timeframe을 unit으로 변환 (1m -> 1, 60m -> 60)
        unit = int(timeframe.replace('m', ''))

        # to_date 설정
        to = to_date  # None이면 최신 데이터부터

        # from_date를 datetime으로 변환 (비교용)
        if from_date is not None:
            count = float('inf')

        all_candles = pd.DataFrame()

        # Bithumb API는 한 번에 최대 200개만 제공
        while len(all_candles) < count:
            # 캔들 데이터 조회
            df = self.get_client.get_minute_candlestick(
                currency=ticker,
                payment_currency=payment_currency,
                unit=unit,
                to=to,
                count=min(200, int(count) if count != float('inf') else 200)
            )
            # 데이터가 없으면 종료
            if df.empty:
                print("⚠️ 더 이상 조회할 데이터가 없습니다.")
                break

            # from_date가 지정된 경우, 해당 날짜 이전 데이터 필터링
            if from_date is not None:
                oldest_date = pd.Timestamp(df.index[0]).strftime("%Y-%m-%d %H:%M:%S")
                if oldest_date < from_date:
                    # from_date 이후의 데이터만 남기고 종료
                    df = df[df.index >= pd.to_datetime(from_date)]
                    all_candles = pd.concat([df, all_candles])
                    break

            # 데이터 합치기
            all_candles = pd.concat([df, all_candles])

            # 중복 인덱스 제거
            all_candles = all_candles[~all_candles.index.duplicated(keep='last')]

            # 200개 미만이면 더 이상 과거 데이터 없음
            if len(df) < 200:
                print("⚠️ 모든 데이터를 조회했습니다.")
                break

            # 다음 조회를 위해 to를 가장 오래된 시간으로 설정
            to = pd.Timestamp(df.index[0]).strftime("%Y-%m-%d %H:%M:%S")

            # 목표 개수 도달 시 종료
            if len(all_candles) >= count:
                break

        # 최종 정렬 및 개수 맞추기
        all_candles = all_candles.sort_index(ascending=True)

        # count가 무한대가 아니면 개수 제한
        if count != float('inf'):
            all_candles = all_candles.tail(int(count))

        return all_candles

    # ========== 추가 조회 메서드 ==========

    def get_ticker_info(self, ticker: str = "BTC", **kwargs) -> Dict[str, Any]:
        """종목 현재가 정보 조회 (BrokerBase 인터페이스 구현)

        Args:
            ticker: 통화 코드

        Returns:
            dict: 현재가 정보
        """
        return self.get_client.get_ticker(ticker, "KRW")

    def get_orderbook(self, ticker: str = "BTC") -> Dict[str, Any]:
        """호가 정보 조회

        Args:
            ticker: 통화 코드

        Returns:
            dict: 호가 정보
        """
        return self.get_client.get_orderbook(ticker, "KRW")


    def get_orders(self, ticker: str = "BTC", order_type: str = "bid") -> Dict[str, Any]:
        """미체결 주문 조회

        Args:
            ticker: 통화 코드
            order_type: 주문 타입 (bid/ask)

        Returns:
            dict: 미체결 주문 목록
        """
        return self.get_client.get_orders(ticker, order_type)


# 테스트 코드
if __name__ == "__main__":
    print("=" * 80)
    print("Bithumb API 2.1.0 클라이언트 테스트")
    print("=" * 80)

    # 클라이언트 초기화
    client = BithumbBroker()

    if not client.is_connected:
        print("❌ API 연결 실패. 테스트를 종료합니다.")
        exit(1)

    # 현재가 조회 테스트
    print("\n[1] 현재가 조회 (BTC)")
    try:
        ticker = client.get_ticker_info("BTC")
        data = ticker.get('data', {})
        print(f"  현재가: {float(data.get('closing_price', 0)):,.0f}원")
        print(f"  24시간 거래량: {float(data.get('units_traded_24H', 0)):,.4f}BTC")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    # 캔들스틱 조회 테스트
    print("\n[2] 1분봉 캔들스틱 조회 (KRW-BTC)")
    try:
        df = client.get_minute_candles(
            ticker="BTC",
            payment_currency="KRW",
            timeframe='1m',
            count=100,
            from_date="2025-10-01 00:01:00",
            to_date="2025-10-01 00:04:00"
        )
        if not df.empty:
            print(df.head())
            print(f"  총 {len(df)}개 캔들 조회 완료")
        else:
            print("  ⚠️ 데이터 없음")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    # 잔고 조회 테스트 (Private API)
    print("\n[3] 잔고 조회")
    try:
        balance_df = client.get_balance()
        if not balance_df.empty:
            print(balance_df.to_string(index=False))
        else:
            print("  ⚠️ 잔고 없음")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    print("\n" + "=" * 80)
