import requests
import urllib3
from j0_config import secret
# SSL 경고 숨김 (테스트용)
urllib3.disable_warnings()

APP_KEY = secret.KIS_DOMESTIC_API_KEY
APP_SECRET = secret.KIS_DOMESTIC_API_SECRET

url = "https://openapi.koreainvestment.com:9443/oauth2/tokenP"

payload = {
    "grant_type": "client_credentials",
    "appkey": APP_KEY,
    "appsecret": APP_SECRET
}

try:
    response = requests.post(
        url,
        json=payload,
        verify=False,   # 테스트용
        timeout=10
    )

    print("상태코드:", response.status_code)
    print("응답:")
    print(response.text)

    if response.status_code == 200:
        data = response.json()

        if "access_token" in data:
            print("\n✅ 토큰 발급 성공")
            print("토큰 길이:", len(data["access_token"]))
        else:
            print("\n⚠️ 200 응답이지만 access_token 없음")

except Exception as e:
    print("\n❌ 예외 발생")
    print(type(e).__name__)
    print(e)