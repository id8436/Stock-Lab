"""Bithumb API 2.1.0 기본 정보"""

# API server root; route versions are specified per endpoint.
BASE_URL = "https://api.bithumb.com"

# Official Bithumb Open API routes.
ENDPOINTS = {
    "ticker": "/v1/ticker",
    "orderbook": "/v1/orderbook",
    "minute_candles": "/v1/candles/minutes/{unit}",
    "daily_candles": "/v1/candles/days",
    "accounts": "/v1/accounts",
    "order_chance": "/v1/orders/chance",
    "orders": "/v1/orders",
    "order": "/v1/order",
    "place_order": "/v2/orders",
    "cancel_order": "/v2/order",
}

# Minute candle intervals supported by Bithumb.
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
