"""Bithumb API 2.1.0 패키지

KIS API 구조를 참고하여 만든 Bithumb API 클라이언트.

주요 모듈:
- base_info: API 기본 정보 (URL, 엔드포인트 등)
- auth_manager: 공식 JWT Bearer 인증 (HS256)
- bithumb_get_request: GET 요청 클라이언트 (조회)
- bithumb_post_request: POST 요청 클라이언트 (주문)
- client: 메인 브로커 클라이언트

사용 예시:
    from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker

    client = BithumbBroker()
    balance = client.get_balance()
    ticker = client.get_ticker("BTC")
"""

from .client import BithumbBroker
from .auth_manager import AuthManager
from .bithumb_get_request import BithumbGetClient
from .bithumb_post_request import BithumbPostClient

__all__ = [
    'BithumbBroker',
    'AuthManager',
    'BithumbGetClient',
    'BithumbPostClient',
]

__version__ = '2.1.0'

