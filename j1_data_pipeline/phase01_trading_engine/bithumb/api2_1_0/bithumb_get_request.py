"""Bithumb API 2.1.0 GET 요청 클라이언트"""
from typing import Optional, Dict, Any
import pandas as pd
from datetime import datetime, timedelta
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager
from j0_config.step01_import_secret_info import requests


class BithumbGetClient:
    """Bithumb API GET 요청 클라이언트

    KIS의 KISGetClient와 유사한 구조로 설계.
    Public API와 Private API를 모두 처리.
    """

    def __init__(self, auth_manager: AuthManager):
        """
        Args:
            auth_manager: 인증 관리자 인스턴스
        """
        self.auth = auth_manager
        self.base_url = auth_manager.base_url

    def _request(self,
                 endpoint: str,
                 params: Optional[Dict] = None,
                 needs_auth: bool = False) -> Any:
        """내부 요청 메서드

        Args:
            endpoint: API 엔드포인트
            params: 요청 파라미터
            needs_auth: 인증 필요 여부

        Returns:
            dict: API 응답 데이터
        """
        url = self.base_url + endpoint
        params = params or {}

        try:
            headers = self.auth.get_headers(params) if needs_auth else {}
            response = requests.get(
                url, params=params or None, headers=headers
            )
            response.raise_for_status()
            result = response.json()

            # Legacy public endpoints use a status field; current v1 APIs return
            # data directly and communicate errors with HTTP status codes.
            if isinstance(result, dict) and result.get("status") not in (None, "0000"):
                raise Exception(f"API Error: {result.get('message')}")

            return result

        except Exception as e:
            response = getattr(e, "response", None)
            response_text = getattr(response, "text", "")
            detail = f" | 응답 본문: {response_text}" if response_text else ""
            raise Exception(f"Bithumb API 요청 실패: {e}{detail}") from e

    # ========== Public API (인증 불필요) ==========

    def get_ticker(self,
                   order_currency: str = "BTC",
                   payment_currency: str = "KRW") -> Dict[str, Any]:
        """현재가 정보 조회

        Args:
            order_currency: 주문 통화 (BTC, ETH 등)
            payment_currency: 결제 통화 (KRW)

        Returns:
            dict: 현재가 정보
        """
        market = f"{payment_currency}-{order_currency}"
        result = self._request("/v1/ticker", {"markets": market})
        ticker = result[0] if isinstance(result, list) and result else {}
        return {
            "status": "0000",
            "data": {
                **ticker,
                "closing_price": ticker.get("trade_price", 0),
                "units_traded_24H": ticker.get("acc_trade_volume_24h", 0),
            },
        }

    def get_orderbook(self,
                      order_currency: str = "BTC",
                      payment_currency: str = "KRW") -> Dict[str, Any]:
        """호가 정보 조회

        Args:
            order_currency: 주문 통화
            payment_currency: 결제 통화

        Returns:
            dict: 호가 정보
        """
        market = f"{payment_currency}-{order_currency}"
        result = self._request("/v1/orderbook", {"markets": market})
        book = result[0] if isinstance(result, list) and result else {}
        units = book.get("orderbook_units", [])
        return {
            "status": "0000",
            "data": {
                "asks": [
                    {"price": unit.get("ask_price"), "quantity": unit.get("ask_size")}
                    for unit in units
                ],
                "bids": [
                    {"price": unit.get("bid_price"), "quantity": unit.get("bid_size")}
                    for unit in units
                ],
            },
        }

    def get_minute_candlestick(self,
                               currency: str = "BTC",
                               payment_currency: str = "KRW",
                               unit: int = 1,
                               to: Optional[str] = None,
                               count: int = 200) -> pd.DataFrame:
        """캔들스틱 데이터 조회 (Bithumb API 2.1.0 공식)

        분봉 캔들 데이터를 조회합니다.

        Args:
            currency: 주문 통화 (BTC, ETH 등)
            payment_currency: 결제 통화 (KRW)
            unit: 분 단위. 가능한 값: 1, 3, 5, 10, 15, 30, 60, 240
            to: 마지막 캔들 시각 (exclusive).
                ISO8061 포맷 (yyyy-MM-dd'T'HH:mm:ss'Z' or yyyy-MM-dd HH:mm:ss)
                비워서 요청시 가장 최근 캔들
            count: 캔들 개수 (최대 200개)

        Returns:
            DataFrame: 캔들스틱 데이터 (인덱스: time, 컬럼: open, high, low, close, volume)
        """
        # 엔드포인트 및 파라미터 구성
        endpoint = f"/v1/candles/minutes/{unit}"

        # market 파라미터 생성 (payment_currency-currency 형식)
        market = f"{payment_currency}-{currency}"

        # URL 파라미터 구성 (requests.get에 params로 전달)
        url = self.base_url + endpoint
        params = {
            "market": market,
            "count": count
        }

        if to:
            to_datetime = datetime.strptime(to, '%Y-%m-%d %H:%M:%S')
            to_datetime += timedelta(seconds=1)
            params["to"] = to_datetime.strftime('%Y-%m-%d %H:%M:%S')

        try:
            # Public API이므로 인증 없이 GET 요청
            headers = {"accept": "application/json"}
            response = requests.get(url, params=params, headers=headers)
            response.raise_for_status()

            # 응답이 리스트 형태로 직접 반환됨 (data 키 없음)
            candles = response.json()

            if not candles or len(candles) == 0:
                return pd.DataFrame()

            # DataFrame 생성
            df = pd.DataFrame(candles)

            # 필요한 컬럼만 선택 및 이름 변경
            df = df.rename(columns={
                'candle_date_time_kst': 'Time',
                'opening_price': 'Open',
                'high_price': 'High',
                'low_price': 'Low',
                'trade_price': 'Close',
                'candle_acc_trade_volume': 'Volume'
            })

            # 시간 컬럼을 datetime으로 변환
            df['Time'] = pd.to_datetime(df['Time'], format='ISO8601')

            # 숫자형 변환
            for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
                df[col] = pd.to_numeric(df[col])

            # 필요한 컬럼만 선택
            df = df[['Time', 'Open', 'High', 'Low', 'Close', 'Volume']]

            # 인덱스 설정 및 정렬 (최신순 -> 과거순)
            df.set_index('Time', inplace=True)
            df.sort_index(inplace=True)
            return df

        except Exception as e:
            raise Exception(f"캔들스틱 조회 실패: {e}")

    def get_daily_candlestick(self,
                              currency: str = "BTC",
                              payment_currency: str = "KRW",
                              from_date: Optional[str] = None,
                              to_date: Optional[str] = None) -> pd.DataFrame:
        """빗썸 공개 24h 캔들 API에서 일봉 OHLCV를 조회한다.

        빗썸 2.1 분봉 엔드포인트는 일봉 단위를 지원하지 않아
        기존 공개 candlestick API의 24h 단위를 사용한다.
        """
        endpoint = "/v1/candles/days"
        try:
            candles = self._request(
                endpoint,
                {"market": f"{payment_currency}-{currency}", "count": 200},
            )
            if not candles:
                return pd.DataFrame()

            frame = pd.DataFrame(candles).rename(columns={
                "opening_price": "Open",
                "high_price": "High",
                "low_price": "Low",
                "trade_price": "Close",
                "candle_acc_trade_volume": "Volume",
            })
            timestamps = pd.to_datetime(frame.pop("candle_date_time_kst"))
            frame.index = pd.DatetimeIndex(timestamps, name="Time")
            for column in ["Open", "High", "Low", "Close", "Volume"]:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
            frame = frame.dropna().sort_index()

            if from_date:
                frame = frame.loc[frame.index >= pd.Timestamp(from_date)]
            if to_date:
                frame = frame.loc[frame.index <= pd.Timestamp(to_date)]
            return frame
        except Exception as e:
            raise Exception(f"일봉 캔들 조회 실패: {e}")

    # ========== Private API (인증 필요) ==========

    def get_balance(self, currency: str = "ALL") -> list[Dict[str, Any]]:
        """잔고 조회

        Args:
            currency: 통화 (ALL, BTC, ETH, KRW 등)

        Returns:
            dict: 잔고 정보
        """
        return self._request("/v1/accounts", needs_auth=True)

    def get_account(self, order_currency: str = "BTC") -> Dict[str, Any]:
        """계좌 정보 조회

        Args:
            order_currency: 주문 통화

        Returns:
            dict: 계좌 정보
        """
        endpoint = "/v1/orders/chance"
        params = {"market": f"KRW-{order_currency}"}
        return self._request(endpoint, params=params, needs_auth=True)

    def get_orders(self,
                   order_currency: str = "BTC",
                   order_type: str = "bid",
                   count: int = 100) -> Dict[str, Any]:
        """미체결 주문 조회

        Args:
            order_currency: 주문 통화
            order_type: 주문 타입 (bid: 매수, ask: 매도)
            count: 조회 개수 (최대 1000)

        Returns:
            dict: 미체결 주문 목록
        """
        endpoint = "/v1/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "state": "wait",
            "limit": min(int(count), 100),
        }
        result = self._request(endpoint, params=params, needs_auth=True)
        if isinstance(result, list):
            result = [order for order in result if order.get("side") == order_type]
        return result

    def get_user_transactions(self,
                              order_currency: str = "BTC",
                              count: int = 20) -> list[Dict[str, Any]]:
        """거래 내역 조회

        Args:
            order_currency: 주문 통화
            count: 조회 개수

        Returns:
            list: 완료된 주문 목록
        """
        endpoint = "/v1/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "state": "done",
            "limit": min(int(count), 100),
        }
        return self._request(endpoint, params=params, needs_auth=True)


# 테스트 코드
if __name__ == "__main__":
    from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager

    print("=" * 80)
    print("Bithumb GET 클라이언트 테스트")
    print("=" * 80)

    # 클라이언트 초기화
    auth = AuthManager()
    client = BithumbGetClient(auth)

    # Public API 테스트
    print("\n[1] 현재가 조회 (BTC/KRW)")
    try:
        ticker = client.get_ticker("BTC", "KRW")
        data = ticker.get('data', {})
        print(f"  현재가: {data.get('closing_price')}원")
        print(f"  거래량: {data.get('units_traded')}BTC")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    # 캔들스틱 조회 테스트
    print("\n[2] 1분봉 캔들스틱 조회 (BTC/KRW, 최근 10개)")
    try:
        df = client.get_minute_candlestick(currency="BTC", payment_currency="KRW", unit=1)
        if not df.empty:
            print(df)
        else:
            print("  ⚠️ 데이터 없음")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    print("\n" + "=" * 80)
