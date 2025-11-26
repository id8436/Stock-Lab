"""Bithumb API 2.1.0 기본 정보"""

# API 서버 URL
BASE_URL = "https://api.bithumb.com"

# API 엔드포인트
ENDPOINTS = {
    # ========== Public API (인증 불필요) - API 2.1.0 공식 ==========
    "ticker": "/public/ticker/{order_currency}_{payment_currency}",
    "orderbook": "/public/orderbook/{order_currency}_{payment_currency}",
    "transaction_history": "/public/transaction_history/{order_currency}_{payment_currency}",

    # ========== Public API (구버전, 비공식) ==========
    # ⚠️ 주의: 아래 엔드포인트는 API 2.1.0 공식 문서에 없지만 아직 작동함
    # 언제든 제거될 수 있으므로 주의 필요
    "candlestick": "/public/candlestick/{order_currency}_{payment_currency}/{chart_intervals}",

    # ========== Private API (인증 필요) - API 2.1.0 공식 ==========
    "account": "/info/account/{order_currency}",
    "balance": "/info/balance/{currency}",
    "wallet_address": "/info/wallet_address/{currency}",
    "ticker_user": "/info/ticker/{order_currency}",
    "orders": "/info/orders/{order_currency}",
    "user_transactions": "/info/user_transactions/{order_currency}",
    "order_detail": "/info/order_detail",

    # ========== 거래 API - API 2.1.0 공식 ==========
    "place_order": "/trade/place",
    "cancel_order": "/trade/cancel",
    "market_buy": "/trade/market_buy",
    "market_sell": "/trade/market_sell",
    "stop_limit": "/trade/stop_limit",
}

# 차트 인터벌 (구버전 캔들스틱용)
CHART_INTERVALS = {
    "1m": "1m",
    "3m": "3m",
    "5m": "5m",
    "10m": "10m",
    "30m": "30m",
    "1h": "1h",
    "6h": "6h",
    "12h": "12h",
    "24h": "24h",
}

# 주문 타입
ORDER_TYPE = {
    "bid": "bid",  # 매수
    "ask": "ask",  # 매도
}

# 주문 방식
ORDER_MODE = {
    "limit": "limit",      # 지정가
    "market": "market",    # 시장가
    "stop_limit": "stop_limit",  # 스탑리밋
}
