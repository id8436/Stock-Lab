"""Bithumb API 2.1.0 POST 요청 클라이언트 (거래 주문)"""
from typing import Optional, Dict, Any
from j0_personal_setting import secret
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0 import base_info

if secret.mode == 'school':
    from j1_data_pipeline.step00_trading_engine import replace_requests as requests
else:
    import requests


class BithumbPostClient:
    """Bithumb API POST 요청 클라이언트 (거래 주문)

    KIS의 KISPostClient와 유사한 구조로 설계.
    매수/매도 주문 및 취소 기능 제공.
    """

    def __init__(self, auth_manager: AuthManager):
        """
        Args:
            auth_manager: 인증 관리자 인스턴스
        """
        self.auth = auth_manager
        self.base_url = auth_manager.base_url

    def _request(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """내부 POST 요청 메서드

        Args:
            endpoint: API 엔드포인트
            params: 요청 파라미터

        Returns:
            dict: API 응답 데이터
        """
        url = self.base_url + endpoint

        try:
            # 인증 헤더 생성
            headers = self.auth.get_headers(endpoint, params)

            # POST 요청
            response = requests.post(url, headers=headers, data=params)
            response.raise_for_status()
            result = response.json()

            # 빗썸 API 에러 체크
            if result.get('status') != '0000':
                raise Exception(f"API Error [{result.get('status')}]: {result.get('message')}")

            return result

        except Exception as e:
            raise Exception(f"Bithumb POST 요청 실패: {e}")

    # ========== 지정가 주문 ==========

    def limit_buy_order(self,
                        order_currency: str,
                        units: float,
                        price: int) -> Dict[str, Any]:
        """지정가 매수 주문

        Args:
            order_currency: 주문 통화 (BTC, ETH 등)
            units: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과 (주문ID 포함)
        """
        endpoint = "/trade/place"
        params = {
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "units": str(units),
            "price": str(price),
            "type": "bid"
        }
        return self._request(endpoint, params)

    def limit_sell_order(self,
                         order_currency: str,
                         units: float,
                         price: int) -> Dict[str, Any]:
        """지정가 매도 주문

        Args:
            order_currency: 주문 통화
            units: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과
        """
        endpoint = "/trade/place"
        params = {
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "units": str(units),
            "price": str(price),
            "type": "ask"
        }
        return self._request(endpoint, params)

    # ========== 시장가 주문 ==========

    def market_buy_order(self,
                         order_currency: str,
                         units: float) -> Dict[str, Any]:
        """시장가 매수 주문

        Args:
            order_currency: 주문 통화
            units: 매수할 금액 (KRW)

        Returns:
            dict: 주문 결과
        """
        endpoint = "/trade/market_buy"
        params = {
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "units": str(units)
        }
        return self._request(endpoint, params)

    def market_sell_order(self,
                          order_currency: str,
                          units: float) -> Dict[str, Any]:
        """시장가 매도 주문

        Args:
            order_currency: 주문 통화
            units: 매도할 수량 (코인 개수)

        Returns:
            dict: 주문 결과
        """
        endpoint = "/trade/market_sell"
        params = {
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "units": str(units)
        }
        return self._request(endpoint, params)

    # ========== 주문 취소 ==========

    def cancel_order(self,
                     order_id: str,
                     order_currency: str,
                     order_type: str) -> Dict[str, Any]:
        """주문 취소

        Args:
            order_id: 주문 ID
            order_currency: 주문 통화
            order_type: 주문 타입 (bid: 매수, ask: 매도)

        Returns:
            dict: 취소 결과
        """
        endpoint = "/trade/cancel"
        params = {
            "order_id": str(order_id),
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "type": order_type
        }
        return self._request(endpoint, params)

    # ========== 스탑리밋 주문 (고급) ==========

    def stop_limit_order(self,
                         order_currency: str,
                         order_type: str,
                         watch_price: int,
                         price: int,
                         units: float) -> Dict[str, Any]:
        """스탑리밋 주문

        Args:
            order_currency: 주문 통화
            order_type: 주문 타입 (bid: 매수, ask: 매도)
            watch_price: 감시 가격 (이 가격에 도달하면 주문 실행)
            price: 주문 가격
            units: 주문 수량

        Returns:
            dict: 주문 결과
        """
        endpoint = "/trade/stop_limit"
        params = {
            "order_currency": order_currency,
            "payment_currency": "KRW",
            "watch_price": str(watch_price),
            "price": str(price),
            "units": str(units),
            "type": order_type
        }
        return self._request(endpoint, params)


# 테스트 코드
if __name__ == "__main__":
    from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager

    print("=" * 80)
    print("Bithumb POST 클라이언트 테스트")
    print("=" * 80)

    # 클라이언트 초기화
    auth = AuthManager()
    client = BithumbPostClient(auth)

    print("\n⚠️  실제 주문은 테스트하지 않습니다.")
    print("⚠️  주문 메서드는 실제 거래 시에만 사용하세요.")

    # 주문 메서드 목록 출력
    print("\n✅ 사용 가능한 주문 메서드:")
    print("  - limit_buy_order(): 지정가 매수")
    print("  - limit_sell_order(): 지정가 매도")
    print("  - market_buy_order(): 시장가 매수")
    print("  - market_sell_order(): 시장가 매도")
    print("  - cancel_order(): 주문 취소")
    print("  - stop_limit_order(): 스탑리밋 주문")

    print("\n" + "=" * 80)

