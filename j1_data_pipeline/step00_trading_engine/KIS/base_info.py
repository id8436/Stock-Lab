"""
api 문서 주소. https://apiportal.koreainvestment.com/apiservice-summary
실전 거래 전용 설정. 백테스팅은 j3_0_back_test/test_machine 사용.
"""

ORDER_TYPES = {
    "LIMIT": "00",
    "MARKET": "01",
}

# ============================================================
# TR ID (거래 ID)
# ============================================================

# --- GET 요청용 TR ID ---
TR_IDS = {
    # 시세 조회
    "TIME_CHART": "FHKST03010200",  # 분봉(시세-시간대별 체결가/차트)
    "INQUIRE_PRICE": "FHKST01010100",  # 주식현재가 시세
    "INQUIRE_ASKING_PRICE": "FHKST01010200",  # 주식현재가 호가

    # 계좌 조회
    "INQUIRE_BALANCE": "TTTC8434R",  # 주식잔고조회
    "INQUIRE_PSBL_ORDER": "TTTC8908R",  # 매수가능조회
    "INQUIRE_DAILY_CCLD": "TTTC8001R",  # 주식 일별 주문 체결 조회
    "INQUIRE_PENDING": "TTTC8036R",  # 주식 미체결 조회

    # --- POST 요청용 TR ID ---
    # 현금 주문 (매수/매도)
    "CASH_ORDER": {
        "buy": "TTTC0802U",   # 실전 매수
        "sell": "TTTC0801U",  # 실전 매도
    },
    # 주문 정정/취소
    "CASH_ORDER_MODIFY": "TTTC0803U",  # 실전 정정/취소
}

# ============================================================
# API 엔드포인트
# ============================================================

ENDPOINTS = {
    # 인증
    "oauth_token": "/oauth2/tokenP",

    # --- GET: 시세 조회 ---
    "minute_chart": "/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice",
    "inquire_price": "/uapi/domestic-stock/v1/quotations/inquire-price",  # 현재가 시세
    "inquire_asking_price": "/uapi/domestic-stock/v1/quotations/inquire-asking-price-exp-ccn",  # 호가

    # --- GET: 계좌 조회 ---
    "inquire_balance": "/uapi/domestic-stock/v1/trading/inquire-balance",
    "inquire_psbl_order": "/uapi/domestic-stock/v1/trading/inquire-psbl-order",
    "inquire_daily_ccld": "/uapi/domestic-stock/v1/trading/inquire-daily-ccld",  # 체결 조회
    "inquire_pending": "/uapi/domestic-stock/v1/trading/inquire-psbl-rvsecncl",  # 미체결 조회

    # --- POST: 주문 실행 ---
    "cash_order": "/uapi/domestic-stock/v1/trading/order-cash",  # 현금 매수/매도
    "modify_order": "/uapi/domestic-stock/v1/trading/order-rvsecncl",  # 주문 정정/취소
}

# ============================================================
# 서버 URL (실전 전용)
# ============================================================
REAL_SERVER = "https://openapi.koreainvestment.com:9443"

# 기본 마켓 구분(J: 주식)
DEFAULT_MARKET_DIV = "J"
