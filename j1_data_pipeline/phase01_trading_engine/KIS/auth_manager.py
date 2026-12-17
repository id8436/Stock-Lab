"""KIS API 인증 관리"""
import time
import json
import os
import hashlib
from typing import Optional
from j0_config import step01_import_secret_info
from j0_config.step01_import_secret_info import requests
from j0_config.infrastructure.runtime_config import get_account_config
from j0_config.infrastructure.paths import get_token_cache_path
from j1_data_pipeline.phase01_trading_engine.KIS import base_info



class TokenManager:
    """REST API 인증 토큰 관리
    토큰은 1분이 안되면 재발급 안되므로 kis_token_cache.json 파일로 저장해두었다 사용한다.
    """
    def __init__(self, app_key=None,
                 app_secret=None,
                 account_no: Optional[str] = None,
                 is_paper: Optional[bool] = None,
                 _token_cache_file = None,
                 account_id: Optional[str] = None):
        account_config = get_account_config(account_id) if account_id else {}
        if account_config and account_config.get("broker_type") not in {"kis_domestic", "kis_overseas"}:
            raise ValueError(f"{account_id} is not a KIS account")
        credentials = account_config.get("credentials", {})
        self.account_id = account_id
        self.app_key = (
            app_key if app_key is not None
            else credentials.get("api_key") or step01_import_secret_info.KIS_DOMESTIC_API_KEY
        )
        self.app_secret = (
            app_secret if app_secret is not None
            else credentials.get("api_secret") or step01_import_secret_info.KIS_DOMESTIC_API_SECRET
        )

        # is_paper=True: 모의투자(VIRTUAL_SERVER), False: 실전투자(REAL_SERVER).
        # 명시적으로 넘기지 않으면 account_info의 계좌별 is_paper 값을 따른다.
        configured_paper = account_config.get("is_paper", False)
        self.is_paper = configured_paper if is_paper is None else is_paper
        self.base_url = base_info.VIRTUAL_SERVER if self.is_paper else base_info.REAL_SERVER

        if account_no is None:
            account_no = account_config.get("account_number")
        if not self.app_key or not self.app_secret:
            raise ValueError(
                f"KIS credentials are missing for account {account_id or 'default'}; "
                "configure KIS_*_API_KEY and KIS_*_API_SECRET environment variables."
            )
        if not account_no:
            raise ValueError(
                f"KIS account number is missing for account {account_id or 'default'}; "
                "configure KIS_*_ACCOUNT_NUMBER."
            )
        self.account_full_no = account_no

        # 계좌번호 파싱 (예: "68053060-01" -> "68053060", "01")
        account_parts = account_no.split("-")
        if len(account_parts) != 2:
            raise ValueError(f"KIS account_no 형식이 잘못되었습니다: {account_no}")
        self.account_no = account_parts[0]
        self.account_prod_cd = account_parts[1]

        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0  # 토큰 유효시간

        # 토큰 캐시는 account_info.py에서 지정한 비공개 디렉터리에 보관한다.
        if _token_cache_file is None:
            # KIS access tokens are issued per application key/mode, not per account.
            cache_key = hashlib.sha256(f"{self.app_key}:{self.is_paper}".encode("utf-8")).hexdigest()[:16]
            shared_cache = get_token_cache_path(f"kis_{cache_key}")
            _token_cache_file = str(shared_cache)
            self._legacy_token_cache_file = get_token_cache_path(account_id) if account_id else None
        else:
            self._legacy_token_cache_file = None

        self._token_cache_file = _token_cache_file
        # 캐시된 토큰 로드
        self._load_cached_token()

    def _load_cached_token(self):
        """캐시된 토큰 로드"""
        cache_file = self._token_cache_file
        if not os.path.exists(cache_file) and self._legacy_token_cache_file:
            cache_file = str(self._legacy_token_cache_file)
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r') as f:
                    cache_data = json.load(f)
                    self._access_token = cache_data.get('access_token')
                    self._token_expires_at = cache_data.get('expires_at', 0)
                    print(f"캐시된 토큰 로드 성공 (만료시간: {time.ctime(self._token_expires_at)})")
            except Exception as e:
                print(f"토큰 캐시 로드 실패: {e}")

    def _save_token_cache(self):
        """토큰을 캐시 파일에 저장"""
        try:
            cache_data = {
                'access_token': self._access_token,
                'expires_at': self._token_expires_at
            }
            with open(self._token_cache_file, 'w') as f:
                json.dump(cache_data, f)
            print(f"토큰 캐시 저장 완료")
        except Exception as e:
            print(f"토큰 캐시 저장 실패: {e}")

    def get_access_token(self) -> str:
        """유효한 액세스 토큰 반환 (필요시 갱신)"""
        if self._is_token_valid():
            return self._access_token or ""

        print("새 토큰 발급 시도...")
        self._refresh_token()
        access_token = self._access_token
        if access_token is None:
            raise RuntimeError("KIS authentication completed without an access token")
        return access_token

    def _is_token_valid(self) -> bool:
        """토큰 유효성 검사 (30초 여유 두기)"""
        is_valid = (
            self._access_token is not None and
            time.time() < self._token_expires_at - 30
        )
        if is_valid:
            remaining = int(self._token_expires_at - time.time())  # 유효한 경우.
        else:
            print("토큰 만료 또는 없음")
        return is_valid

    def _refresh_token(self) -> None:
        """새 토큰 발급"""
        url = f"{self.base_url}{base_info.ENDPOINTS['oauth_token']}"

        payload = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "appsecret": self.app_secret
        }

        headers = {"Content-Type": "application/json"}

        response = requests.post(url, headers=headers, json=payload)
        if not response.ok:
            raise Exception(f"토큰 발급 실패: {response.status_code} - {response.text}")

        token_data = response.json()

        self._access_token = token_data.get("access_token")
        expires_in = int(token_data.get("expires_in", 3600))

        if not self._access_token:
            raise Exception(f"액세스 토큰을 받지 못했습니다: {token_data}")

        self._token_expires_at = time.time() + expires_in

        # 새 토큰을 캐시에 저장
        self._save_token_cache()
        print(f"새 토큰 발급 완료 (유효기간: {expires_in}초)")


if __name__ == "__main__":
    # 보안키 발급 테스트
    token_manager = TokenManager()
    token = token_manager.get_access_token()
    print(token)
