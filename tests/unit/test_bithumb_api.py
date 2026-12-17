import base64
import hashlib
import hmac
import json
import math
from urllib.parse import urlencode

from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0 import bithumb_get_request
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0 import bithumb_post_request
from j1_data_pipeline.phase01_trading_engine.core import proxy_requests


class FakeResponse:
    def __init__(self, body, status_code=200):
        self.body = body
        self.status_code = status_code
        self.text = ""

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


def test_jwt_has_bithumb_claims_and_query_hash():
    auth = AuthManager(api_key="test-access", api_secret="test-secret")
    params = {"market": "KRW-BTC", "state": "wait"}

    token = auth.create_token(params)
    encoded_header, encoded_payload, encoded_signature = token.split(".")
    decode_segment = lambda segment: base64.urlsafe_b64decode(
        segment + "=" * (-len(segment) % 4)
    )
    header = json.loads(decode_segment(encoded_header))
    payload = json.loads(decode_segment(encoded_payload))
    expected_signature = hmac.new(
        b"test-secret",
        f"{encoded_header}.{encoded_payload}".encode("ascii"),
        hashlib.sha256,
    ).digest()

    assert header == {"alg": "HS256", "typ": "JWT"}
    assert hmac.compare_digest(decode_segment(encoded_signature), expected_signature)
    assert payload["access_key"] == "test-access"
    assert payload["nonce"]
    assert isinstance(payload["timestamp"], int)
    assert payload["query_hash"] == hashlib.sha512(
        urlencode(params).encode("utf-8")
    ).hexdigest()
    assert payload["query_hash_alg"] == "SHA512"


def test_balance_uses_official_private_accounts_endpoint(monkeypatch):
    auth = AuthManager(api_key="test-access", api_secret="test-secret")
    client = bithumb_get_request.BithumbGetClient(auth)
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse([{"currency": "KRW", "balance": "1000", "locked": "0"}])

    monkeypatch.setattr(bithumb_get_request.requests, "get", fake_get)

    result = client.get_balance()

    assert isinstance(result, list)
    assert result[0].get("currency") == "KRW"
    assert calls[0][0].endswith("/v1/accounts")
    assert calls[0][1]["headers"]["Authorization"].startswith("Bearer ")
    assert calls[0][1]["params"] is None


def test_public_ticker_passes_headers_object(monkeypatch):
    auth = AuthManager(api_key="test-access", api_secret="test-secret")
    client = bithumb_get_request.BithumbGetClient(auth)
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse([{"market": "KRW-BTC", "trade_price": 50000000}])

    monkeypatch.setattr(bithumb_get_request.requests, "get", fake_get)

    result = client.get_ticker("BTC", "KRW")

    assert result["data"]["closing_price"] == 50000000
    assert calls[0][1]["headers"] == {}


def test_proxy_get_payload_includes_target_url_and_headers_object(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse({"ok": True})

    monkeypatch.setattr(proxy_requests, "proxy_url", "http://proxy.test/requests/proxy_request/")
    monkeypatch.setattr(proxy_requests._real_requests, "post", fake_post)

    proxy_requests.get("https://api.bithumb.com/v1/ticker", headers={})

    payload = calls[0][1]["json"]
    assert payload["target_url"] == "https://api.bithumb.com/v1/ticker"
    assert payload["headers"] == {}


def test_order_request_uses_json_and_current_v2_endpoint(monkeypatch):
    auth = AuthManager(api_key="test-access", api_secret="test-secret")
    client = bithumb_post_request.BithumbPostClient(auth)
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse({"order_id": "order-1", "market": "KRW-BTC"}, 201)

    monkeypatch.setattr(bithumb_post_request.requests, "post", fake_post)

    result = client.market_buy_order("BTC", 25000)

    assert result["order_id"] == "order-1"
    assert calls[0][0].endswith("/v2/orders")
    assert calls[0][1]["json"] == {
        "market": "KRW-BTC",
        "side": "bid",
        "price": "25000",
        "order_type": "price",
    }
    assert calls[0][1]["headers"]["Authorization"].startswith("Bearer ")
    assert calls[0][1]["headers"]["Content-Type"] == "application/json; charset=utf-8"


def test_order_cancel_uses_delete_and_order_id_query(monkeypatch):
    auth = AuthManager(api_key="test-access", api_secret="test-secret")
    client = bithumb_post_request.BithumbPostClient(auth)
    calls = []

    def fake_delete(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse({"order_id": "order-1"})

    monkeypatch.setattr(bithumb_post_request.requests, "delete", fake_delete)

    result = client.cancel_order("order-1", "BTC", "bid")

    assert result["order_id"] == "order-1"
    assert calls[0][0].endswith("/v2/order")
    assert calls[0][1]["params"] == {"order_id": "order-1"}


def test_broker_converts_accounts_response_to_balance_frame():
    broker = BithumbBroker.__new__(BithumbBroker)
    broker.last_balance_error = None

    class FakeGetClient:
        def get_balance(self):
            return [
                {"currency": "KRW", "balance": "1000", "locked": "25"},
                {
                    "currency": "BTC",
                    "balance": "0.1",
                    "locked": "0.02",
                    "avg_buy_price": "50000000",
                },
            ]

        def get_ticker(self, currency, payment_currency):
            return {"data": {"closing_price": 60000000}}

    broker.get_client = FakeGetClient()
    balance = broker.get_balance()
    btc = balance.loc[balance["통화"] == "BTC"].iloc[0]

    assert math.isclose(btc["보유수량"], 0.12)
    assert math.isclose(btc["사용가능"], 0.1)
    assert math.isclose(btc["거래중"], 0.02)
    assert math.isclose(btc["평가금액(KRW)"], 7_200_000)
    assert broker.last_balance_error is None






