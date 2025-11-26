"""KIS API 인증 관리"""
import time
import json
import os
from typing import Optional
from j0_personal_setting import secret
from j1_data_pipeline.step00_trading_engine.KIS import base_info

if secret.mode == 'school':
    from j1_data_pipeline.step00_trading_engine import replace_requests as requests
else:
    import requests

class TokenManager:
    """REST API 인증 토큰 관리
    토큰은 1분이 안되면 재발급 안되므로 kis_token_cache.json 파일로 저장해두었다 사용한다.
    """
    def __init__(self, app_key=secret.KIS_API_Key,
                 app_secret = secret.KIS_API_Secret,
                 account_no: str = secret.KIS_my_account,
                 _token_cache_file = None):
        self.app_key = app_key
        self.app_secret = app_secret
        self.base_url = base_info.REAL_SERVER  # 실전 서버만 사용

        # 계좌번호 파싱 (예: "68053060-01" -> "68053060", "01")
        account_parts = account_no.split("-")
        self.account_no = account_parts[0]
        self.account_prod_cd = account_parts[1]

        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0  # 토큰 유효시간

        # 토큰 캐시 파일 경로 (기본값: j5_personal_trading/KIS 폴더)
        if _token_cache_file is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.abspath(os.path.join(current_dir, "..", "..", ".."))
            personal_dir = os.path.join(project_root, "j5_personal_trading", "KIS")
            os.makedirs(personal_dir, exist_ok=True)  # 폴더 없으면 생성
            _token_cache_file = os.path.join(personal_dir, "kis_token_cache.json")
        
        self._token_cache_file = _token_cache_file
        # 캐시된 토큰 로드
        self._load_cached_token()

    def _load_cached_token(self):
        """캐시된 토큰 로드"""
        if os.path.exists(self._token_cache_file):
            try:
                with open(self._token_cache_file, 'r') as f:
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
            return self._access_token

        print("새 토큰 발급 시도...")
        self._refresh_token()
        return self._access_token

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

        response = requests.post(url, headers=headers, data=json.dumps(payload))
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
