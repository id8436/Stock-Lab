"""
api 문서 주소. https://apiportal.koreainvestment.com/apiservice-summary
실전/모의투자 겸용 설정 (KIS_is_paper 로 분기). 백테스팅은 j3_0_back_test/test_machine 사용.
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

# 모의투자(Paper Trading) 전용 TR ID.
# KIS 개발자센터 공식 규칙: 실전 TR(T로 시작) <-> 모의 TR(V로 시작) 1:1 대응.
# ⚠️ 아래 값은 공개된 KIS Open API 컨벤션 기반 추정값입니다.
#    실거래 반영 전 KIS 개발자센터(공식 문서/샘플 저장소)에서 최종 확인하세요.
TR_IDS["CASH_ORDER_PAPER"] = {
    "buy": "VTTC0802U",   # 모의 매수
    "sell": "VTTC0801U",  # 모의 매도
}
TR_IDS["CASH_ORDER_MODIFY_PAPER"] = "VTTC0803U"  # 모의 정정/취소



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
# 서버 URL (실전 / 모의투자)
# ============================================================
REAL_SERVER = "https://openapi.koreainvestment.com:9443"
VIRTUAL_SERVER = "https://openapivts.koreainvestment.com:29443"  # 모의투자(Paper Trading) 서버

# 기본 마켓 구분(J: 주식)
DEFAULT_MARKET_DIV = "J"
