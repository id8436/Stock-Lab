"""Bithumb API 2.1.0 인증 관리"""
import base64
import hashlib
import hmac
import json
import time
import urllib.parse
import uuid
from typing import Optional
from j0_config.infrastructure.runtime_config import get_account_config
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0 import base_info




class AuthManager:
    """Bithumb API 인증 관리 클래스

    빗썸 Private API 공식 JWT 인증을 요청마다 생성합니다.
    """

    def __init__(self,
                 api_key: Optional[str] = None,
                 api_secret: Optional[str] = None,
                 account_id: Optional[str] = None):
        """
        Args:
            api_key/api_secret: 선택된 계좌의 account_info 설정에서 가져옵니다.
        """
        account_config = get_account_config(account_id) if account_id else {}
        if account_config and account_config.get("broker_type") != "bithumb":
            raise ValueError(f"{account_id} is not a Bithumb account")
        credentials = account_config.get("credentials", {})
        self.api_key = api_key if api_key is not None else credentials.get("api_key")
        self.api_secret = api_secret if api_secret is not None else credentials.get("api_secret")
        if not self.api_key or not self.api_secret:
            raise ValueError(
                f"Bithumb credentials are missing for account {account_id or 'default'}; "
                "configure BITHUMB_API_KEY and BITHUMB_API_SECRET in j0_config/secret.py."
            )
        self.base_url = base_info.BASE_URL

    def create_token(self, params: Optional[dict] = None) -> str:
        """Create a Bithumb JWT, hashing request parameters when present."""
        payload = {
            "access_key": self.api_key,
            "nonce": str(uuid.uuid4()),
            "timestamp": round(time.time() * 1000),
        }
        if params:
            query_string = urllib.parse.urlencode(params, doseq=True)
            payload["query_hash"] = hashlib.sha512(
                query_string.encode("utf-8")
            ).hexdigest()
            payload["query_hash_alg"] = "SHA512"

        header = {"alg": "HS256", "typ": "JWT"}
        encoded_header = self._base64url(json.dumps(header, separators=(",", ":")).encode())
        encoded_payload = self._base64url(json.dumps(payload, separators=(",", ":")).encode())
        signing_input = f"{encoded_header}.{encoded_payload}"
        signature = hmac.new(
            self.api_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
        ).digest()
        return f"{signing_input}.{self._base64url(signature)}"

    @staticmethod
    def _base64url(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    def get_headers(self, params: Optional[dict] = None, json_body: bool = False) -> dict:
        """Return official Bearer JWT headers for a request."""
        headers = {"Authorization": f"Bearer {self.create_token(params)}"}
        if json_body:
            headers["Content-Type"] = "application/json; charset=utf-8"
        return headers


