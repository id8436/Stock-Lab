"""Copy to step02_fill_account_info.py; fill in account-specific data only."""
from j0_config import step01_import_secret_info as service_keys

accounts = {
    "kis_domestic": {
        "broker_type": "kis_domestic",  # 사용할 브로커 종류
        "market": "KOSPI",  # 이 계좌가 거래할 시장 코드
        "payment_currency": "KRW",  # 주문 금액과 잔고의 기준 통화
        "account_number": "",  # 증권사 계좌번호를 입력하세요
        "credentials": {  # step01에 적은 API 키 중 이 계좌에서 쓸 키를 연결
            "api_key": service_keys.KIS_DOMESTIC_API_KEY,
            "api_secret": service_keys.KIS_DOMESTIC_API_SECRET,
        },
        "fees": {  # 수수료율은 비율(0.0025 = 0.25%), 나머지는 통화 금액
            "commission_rate": 0.0025,  # 거래 수수료율
            "flat_fee": 0.0,  # 주문마다 추가되는 고정 수수료
            "minimum_fee": 0.0,  # 거래당 최소 수수료
            "minimum_order": 0.0,  # 최소 주문 금액
        },
    },
    "kis_overseas": {
        "broker_type": "kis_overseas",  # 사용할 브로커 종류
        "market": "NASDAQ",  # 이 계좌가 거래할 시장 코드
        "payment_currency": "USD",  # 주문 금액과 잔고의 기준 통화
        "account_number": "",  # 증권사 계좌번호를 입력하세요
        "credentials": {  # 별도 해외 키가 없으면 국내 키를 재사용
            "api_key": getattr(service_keys, "KIS_OVERSEAS_API_KEY", "") or service_keys.KIS_DOMESTIC_API_KEY,
            "api_secret": getattr(service_keys, "KIS_OVERSEAS_API_SECRET", "") or service_keys.KIS_DOMESTIC_API_SECRET,
        },
        "fees": {
            "commission_rate": 0.0025,  # 거래 수수료율 (0.0025 = 0.25%)
            "flat_fee": 0.0,  # 주문마다 추가되는 고정 수수료
            "minimum_fee": 0.0,  # 거래당 최소 수수료
            "minimum_order": 0.0,  # 최소 주문 금액
        },
    },
    "bithumb_spot": {
        "broker_type": "bithumb",  # 사용할 브로커 종류
        "market": "CRYPTO",  # 거래 자산 종류
        "payment_currency": "KRW",  # 주문 금액과 잔고의 기준 통화
        "account_number": None,  # 해당하지 않는 항목은 None
        "credentials": {  # step01에 적은 빗썸 API 키를 연결
            "api_key": service_keys.BITHUMB_API_KEY,
            "api_secret": service_keys.BITHUMB_API_SECRET,
        },
        "fees": {
            "commission_rate": 0.0025,  # 거래 수수료율 (0.0025 = 0.25%)
            "flat_fee": 0.0,  # 주문마다 추가되는 고정 수수료
            "minimum_fee": 0.0,  # 거래당 최소 수수료
            "minimum_order": 0.0,  # 최소 주문 금액
        },
    },
}

