"""
KIS 해외주식 API 기본 정보
참조: https://apiportal.koreainvestment.com/apiservice-summary
"""

# ============================================================
# 거래소 코드 매핑
# ============================================================

# 시장명 → 시세/분봉 조회용 거래소 코드 (EXCD)
MARKET_TO_EXCD = {
    'NASDAQ': 'NAS',
    'NYSE':   'NYS',
    'AMEX':   'AMS',
    'HKEX':   'HKS',
    'TSE':    'TSE',
    'SSE':    'SHS',   # 상하이
}

# 시장명 → 주문용 거래소 코드 (OVRS_EXCG_CD)
MARKET_TO_ORDER_EXCD = {
    'NASDAQ': 'NASD',
    'NYSE':   'NYSE',
    'AMEX':   'AMEX',
    'HKEX':   'SEHK',
    'TSE':    'TKSE',
}

# 미국 주문 TR ID (실전)
# NASD/NYSE/AMEX 모두 동일 엔드포인트 · 동일 TR ID 사용
US_MARKETS = {'NASDAQ', 'NYSE', 'AMEX'}

# ============================================================
# TR ID
# ============================================================

TR_IDS = {
    # GET — 시세
    "OVRS_PRICE":           "HHDFS00000300",   # 해외주식 현재가
    "OVRS_ASKING_PRICE":    "HHDFS76200100",   # 해외주식 호가
    "OVRS_TIME_CHART":      "HHDFS76950200",   # 해외주식 분봉

    # GET — 계좌
    "INQUIRE_BALANCE_US":   "TTTS3012R",       # 미국 실전 잔고
    "INQUIRE_BALANCE_OTHER":"TTTS3013R",       # 기타(홍콩 등) 실전 잔고
    "INQUIRE_PSAMOUNT":     "TTTS3007R",       # 해외주식 매수가능금액

    # GET — 체결/미체결
    "INQUIRE_CCNL":         "TTTS3035R",       # 해외주식 일별 주문체결
    "INQUIRE_NCCS":         "TTTS3018R",       # 해외주식 미체결

    # POST — 미국 주문 (실전)
    "OVRS_ORDER_BUY":       "TTTT1002U",       # 미국 실전 매수
    "OVRS_ORDER_SELL":      "TTTT1006U",       # 미국 실전 매도
    "OVRS_ORDER_MODIFY":    "TTTT1004U",       # 미국 실전 정정/취소
}

# ============================================================
# 엔드포인트
# ============================================================

ENDPOINTS = {
    # 시세
    "ovrs_price":           "/uapi/overseas-price/v1/quotations/price",
    "ovrs_asking_price":    "/uapi/overseas-price/v1/quotations/inquire-asking-price",
    "ovrs_time_chart":      "/uapi/overseas-price/v1/quotations/inquire-time-itemchartprice",

    # 계좌
    "inquire_balance":      "/uapi/overseas-stock/v1/trading/inquire-balance",
    "inquire_psamount":     "/uapi/overseas-stock/v1/trading/inquire-psamount",
    "inquire_ccnl":         "/uapi/overseas-stock/v1/trading/inquire-ccnl",
    "inquire_nccs":         "/uapi/overseas-stock/v1/trading/inquire-nccs",

    # 주문
    "order":                "/uapi/overseas-stock/v1/trading/order",
    "order_modify":         "/uapi/overseas-stock/v1/trading/order-rvsecncl",
}

# 주문 구분 코드
ORDER_TYPE = {
    "MARKET": "00",    # 지정가(해외는 시장가가 없고 LOO/MOO 등 특수 주문임)
    "LIMIT":  "00",    # 지정가
}
# ※ KIS 해외주식은 국내처럼 '01 시장가'가 없음.
#   'LOO(시장가 시작)' 등을 쓰려면 ORD_DVSN에 별도 코드 사용.
#   단순 지정가("00")가 가장 범용적이므로 기본값으로 사용.

