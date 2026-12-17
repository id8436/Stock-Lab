"""Bithumb API 2.1.0 POST 요청 클라이언트 (거래 주문)"""
from typing import Dict, Any
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager

from j0_config.step01_import_secret_info import requests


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

    def _request(self, method: str, endpoint: str,
                 params: Dict[str, Any]) -> Dict[str, Any]:
        """Send a JWT-authenticated JSON or query-parameter request."""
        url = self.base_url + endpoint
        try:
            is_json = method.upper() == "POST"
            headers = self.auth.get_headers(params, json_body=is_json)
            if is_json:
                response = requests.post(url, json=params, headers=headers)
            elif method.upper() == "DELETE":
                response = requests.delete(url, params=params, headers=headers)
            else:
                raise ValueError(f"Unsupported Bithumb private method: {method}")

            response.raise_for_status()
            result = response.json()
            if isinstance(result, dict) and result.get("error"):
                error = result["error"]
                raise RuntimeError(
                    f"{error.get('name', 'Bithumb API error')}: "
                    f"{error.get('message', '')}"
                )
            return result
        except Exception as e:
            response = getattr(e, "response", None)
            response_text = getattr(response, "text", "")
            detail = f" | 응답 본문: {response_text}" if response_text else ""
            raise Exception(f"Bithumb {method.upper()} 요청 실패: {e}{detail}") from e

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
        endpoint = "/v2/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "side": "bid",
            "price": str(price),
            "volume": str(units),
            "order_type": "limit",
        }
        return self._request("POST", endpoint, params)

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
        endpoint = "/v2/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "side": "ask",
            "price": str(price),
            "volume": str(units),
            "order_type": "limit",
        }
        return self._request("POST", endpoint, params)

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
        endpoint = "/v2/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "side": "bid",
            "price": str(units),
            "order_type": "price",
        }
        return self._request("POST", endpoint, params)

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
        endpoint = "/v2/orders"
        params = {
            "market": f"KRW-{order_currency}",
            "side": "ask",
            "volume": str(units),
            "order_type": "market",
        }
        return self._request("POST", endpoint, params)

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
        return self._request("DELETE", "/v2/order", {"order_id": str(order_id)})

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
        raise NotImplementedError(
            "The current Bithumb API does not provide the legacy stop-limit endpoint."
        )


# 테스트 코드
if __name__ == "__main__":
    from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager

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

