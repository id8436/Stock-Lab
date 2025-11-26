"""Bithumb API 2.1.0 인증 관리"""
import time
import math
import base64
import hmac
import hashlib
import urllib.parse
from typing import Optional
from j0_personal_setting import secret
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0 import base_info

if secret.mode == 'school':
    from j1_data_pipeline.step00_trading_engine import replace_requests as requests
else:
    import requests


class AuthManager:
    """Bithumb API 인증 관리 클래스

    KIS와 달리 Bithumb은 매 요청마다 HMAC-SHA512 서명을 생성해야 함.
    토큰 캐싱이 필요 없고, API Key와 Secret으로 직접 서명 생성.
    """

    def __init__(self,
                 api_key: Optional[str] = None,
                 api_secret: Optional[str] = None):
        """
        Args:
            api_key: Bithumb API Key (기본값: secret.bithumb_api_key)
            api_secret: Bithumb API Secret (기본값: secret.bithumb_api_secret)
        """
        self.api_key = api_key or secret.bithumb_api_key
        self.api_secret = api_secret or secret.bithumb_api_secret
        self.base_url = base_info.BASE_URL

    def _get_nonce(self) -> str:
        """nonce 생성 (microsecond timestamp)

        빗썸 API는 nonce를 사용하여 재전송 공격을 방지함.
        nonce는 millisecond 단위의 타임스탬프.

        Returns:
            str: microsecond 단위 timestamp (13자리)
        """
        mt = time.time()
        mt_array = f'{mt:.6f}'.split(".")
        return mt_array[0] + mt_array[1][:3]  # 밀리초까지만 (13자리)

    def _create_signature(self, endpoint: str, params: dict, nonce: str) -> str:
        """API 서명 생성

        HMAC-SHA512 알고리즘으로 서명 생성.

        Args:
            endpoint: API 엔드포인트 경로 (예: /info/balance)
            params: 요청 파라미터
            nonce: nonce 값

        Returns:
            str: Base64 인코딩된 서명
        """
        # 1. 파라미터를 URL 인코딩
        query_string = urllib.parse.urlencode(params)

        # 2. 서명할 데이터 생성: endpoint + \0 + query_string + \0 + nonce
        data = endpoint + chr(0) + query_string + chr(0) + nonce

        # 3. HMAC-SHA512 해시 생성
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            data.encode('utf-8'),
            hashlib.sha512
        )

        # 4. Base64 인코딩
        return base64.b64encode(signature.hexdigest().encode('utf-8')).decode('utf-8')

    def get_headers(self, endpoint: str, params: dict) -> dict:
        """인증 헤더 생성

        Args:
            endpoint: API 엔드포인트 경로
            params: 요청 파라미터

        Returns:
            dict: 인증 헤더 (Api-Key, Api-Sign, Api-Nonce)
        """
        nonce = self._get_nonce()
        signature = self._create_signature(endpoint, params, nonce)

        return {
            'Api-Key': self.api_key,
            'Api-Sign': signature,
            'Api-Nonce': nonce,
            'Content-Type': 'application/x-www-form-urlencoded'
        }


# 테스트 코드
if __name__ == "__main__":
    # AuthManager 초기화
    auth = AuthManager()

    print("=" * 80)
    print("Bithumb API 인증 관리 테스트")
    print("=" * 80)

    # nonce 생성 테스트
    nonce = auth._get_nonce()
    print(f"\n✅ Nonce 생성: {nonce}")

    # 서명 생성 테스트
    test_endpoint = "/info/balance"
    test_params = {"currency": "BTC"}
    signature = auth._create_signature(test_endpoint, test_params, nonce)
    print(f"✅ 서명 생성: {signature[:50]}...")

    # 헤더 생성 테스트
    headers = auth.get_headers(test_endpoint, test_params)
    print(f"\n✅ 인증 헤더 생성:")
    for key, value in headers.items():
        if key == 'Api-Sign':
            print(f"  {key}: {value[:50]}...")
        else:
            print(f"  {key}: {value}")

    print("\n" + "=" * 80)

