"""기본 프로젝트의 설정을 여기서 관리한다.
 개인의 정보를 담는 곳이기에, 내용이 달라질 수 있으니, git에서 제외한다."""
from j0_config import secret as raw
from j0_config.secret import KIS_FAMILY_API_KEY

# mode. school이냐. school이면 ssl 오류 때문에 다른 방법을 써야 할 때가 있음.
PROXY_MODE = raw.PROXY_MODE
PROXY_SERVER = raw.PROXY_SERVER
# requests 지정
if PROXY_MODE == 'school':
    from j1_data_pipeline.phase01_trading_engine.core import proxy_requests as requests
else:
    import requests
requests = requests

# Korean Investment & Securities domestic-stock API.
# Fill KIS_DOMESTIC_API_KEY / KIS_DOMESTIC_API_SECRET in secret.py.
KIS_DOMESTIC_API_KEY = raw.KIS_DOMESTIC_API_KEY
KIS_DOMESTIC_API_SECRET = raw.KIS_DOMESTIC_API_SECRET
KIS_ISA_API_KEY = raw.KIS_ISA_API_KEY
KIS_ISA_API_SECRET = raw.KIS_ISA_API_SECRET
KIS_FAMILY_API_KEY = raw.KIS_FAMILY_API_KEY
KIS_FAMILY_API_SECRET = raw.KIS_FAMILY_API_SECRET


# Bithumb spot-trading API. Requires its own Bithumb API key and secret.
# https://www.bithumb.com/react/api-support/management-api?utm_source=coincat.tax
BITHUMB_API_KEY = raw.BITHUMB_API_KEY
BITHUMB_API_SECRET = raw.BITHUMB_API_SECRET

# Optional services used by market-data/database integrations.
FINNHUB_API_KEY = raw.FINNHUB_API_KEY
DB_PASSWORD = raw.DB_PASSWORD

# DB 정보 및 설정.
DB_TYPE = 'sqlite'  # 어떤 DB를 사용할 것인가?
DB_USER = raw.DB_USER
DB_PASSWORD = raw.DB_PASSWORD
DB_HOST = raw.DB_HOST
DB_PORT = raw.DB_PORT
DB_NAME = raw.DB_NAME
DB_CHARSET = raw.DB_CHARSET
DB_RAISE_ON_WARNINGS = raw.DB_RAISE_ON_WARNINGS
