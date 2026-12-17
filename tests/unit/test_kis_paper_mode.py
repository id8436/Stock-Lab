"""KIS 모의투자(paper trading) 분기 검증.

TokenManager.base_url / KISPostClient·KISGetClient의 TR_ID·서버 선택 /
KISOverseasPostClient의 명시적 차단 가드가 `is_paper` 값에 따라 올바르게
동작하는지 확인한다.

네트워크 호출은 전혀 발생하지 않는다(토큰 발급/주문 전송 모두 monkeypatch로 대체).
실제 secret.py 값(app_key 등)에도 의존하지 않는다 — 모든 자격증명은 더미 값을 직접 주입.
"""
from __future__ import annotations

import pytest

from j1_data_pipeline.phase01_trading_engine.KIS import base_info
from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import kis_get_request
from j1_data_pipeline.phase01_trading_engine.KIS import kis_post_request
from j1_data_pipeline.phase01_trading_engine.KIS.kis_get_request import KISGetClient
from j1_data_pipeline.phase01_trading_engine.KIS.kis_post_request import KISPostClient
from j1_data_pipeline.phase01_trading_engine.KIS import overseas_post_request
from j1_data_pipeline.phase01_trading_engine.KIS.overseas_post_request import KISOverseasPostClient


# ======================================================================
# 공용 헬퍼
# ======================================================================

class _FakeResponse:
    """requests.get/post()가 반환하는 정상 응답을 흉내내는 더미 객체."""

    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _RecordingCall:
    """requests.get/post 호출을 가로채 인자를 기록하고 가짜 응답을 반환."""

    def __init__(self, payload: dict = None):
        self.calls = []
        self._payload = payload or {"rt_cd": "0", "output": {"ODNO": "TEST_ODNO"}}

    def __call__(self, url, headers=None, params=None, data=None, timeout=10):
        self.calls.append({"url": url, "headers": headers, "params": params, "data": data})
        return _FakeResponse(self._payload)


def _make_token_manager(tmp_path, is_paper: bool) -> TokenManager:
    """네트워크/실제 secret.py ��과 무관한 TokenManager 생성."""
    tm = TokenManager(
        app_key="dummy_key",
        app_secret="dummy_secret",
        account_no="12345678-01",
        is_paper=is_paper,
        _token_cache_file=str(tmp_path / "kis_token_cache_test.json"),
    )
    # 실제 토큰 발급(HTTP) 없이 더미 토큰만 반환하도록 대체
    tm.get_access_token = lambda: "dummy_access_token"
    return tm


class _FakeOverseasTokenMgr:
    """duck-typed 대역 — 실제 TokenManager 없이 is_paper 분기만 검증."""

    def __init__(self, is_paper: bool):
        self.app_key = "dummy"
        self.app_secret = "dummy"
        self.account_no = "12345678"
        self.account_prod_cd = "01"
        self.is_paper = is_paper
        self.base_url = base_info.VIRTUAL_SERVER if is_paper else base_info.REAL_SERVER

    def get_access_token(self):
        return "dummy_access_token"


# ======================================================================
# TokenManager.base_url / is_paper 분기
# ======================================================================

def test_token_manager_paper_uses_virtual_server(tmp_path):
    tm = _make_token_manager(tmp_path, is_paper=True)
    assert tm.is_paper is True
    assert tm.base_url == base_info.VIRTUAL_SERVER


def test_token_manager_real_uses_real_server(tmp_path):
    tm = _make_token_manager(tmp_path, is_paper=False)
    assert tm.is_paper is False
    assert tm.base_url == base_info.REAL_SERVER


def test_token_manager_defaults_to_secret_when_not_specified(tmp_path, monkeypatch):
    """is_paper를 생략하면 account_info의 계좌 설정을 따른다."""
    import j0_config.step02_fill_account_info as account_info_module
    monkeypatch.setattr(account_info_module, "KIS_is_paper", True, raising=False)

    tm = TokenManager(
        app_key="dummy_key",
        app_secret="dummy_secret",
        account_no="12345678-01",
        _token_cache_file=str(tmp_path / "kis_token_cache_test2.json"),
    )
    assert tm.is_paper is True
    assert tm.base_url == base_info.VIRTUAL_SERVER


# ======================================================================
# KISPostClient — 국내 매수/매도/취소 TR_ID·서버 분기
# ======================================================================

def test_domestic_post_client_uses_paper_tr_id_when_is_paper(tmp_path, monkeypatch):
    tm = _make_token_manager(tmp_path, is_paper=True)
    client = KISPostClient(tm)

    recorder = _RecordingCall()
    monkeypatch.setattr(kis_post_request.requests, "post", recorder)

    client.market_buy_order("005930", 1)
    client.market_sell_order("005930", 1)
    client.cancel_order("005930", "ORDNO1", 1)

    assert recorder.calls[0]["headers"]["tr_id"] == base_info.TR_IDS["CASH_ORDER_PAPER"]["buy"]
    assert recorder.calls[1]["headers"]["tr_id"] == base_info.TR_IDS["CASH_ORDER_PAPER"]["sell"]
    assert recorder.calls[2]["headers"]["tr_id"] == base_info.TR_IDS["CASH_ORDER_MODIFY_PAPER"]
    assert all(call["url"].startswith(base_info.VIRTUAL_SERVER) for call in recorder.calls)


def test_domestic_post_client_uses_real_tr_id_when_not_paper(tmp_path, monkeypatch):
    tm = _make_token_manager(tmp_path, is_paper=False)
    client = KISPostClient(tm)

    recorder = _RecordingCall()
    monkeypatch.setattr(kis_post_request.requests, "post", recorder)

    client.market_buy_order("005930", 1)
    client.market_sell_order("005930", 1)

    assert recorder.calls[0]["headers"]["tr_id"] == base_info.TR_IDS["CASH_ORDER"]["buy"]
    assert recorder.calls[1]["headers"]["tr_id"] == base_info.TR_IDS["CASH_ORDER"]["sell"]
    assert all(call["url"].startswith(base_info.REAL_SERVER) for call in recorder.calls)


# ======================================================================
# KISGetClient — 시세조회도 동일하게 token_mgr.base_url을 따르는지 확인
# ======================================================================

def test_domestic_get_client_follows_token_mgr_base_url(tmp_path, monkeypatch):
    tm = _make_token_manager(tmp_path, is_paper=True)
    client = KISGetClient(tm)

    recorder = _RecordingCall(payload={"rt_cd": "0"})
    monkeypatch.setattr(kis_get_request.requests, "get", recorder)

    client._request("/uapi/domestic-stock/v1/quotations/inquire-price",
                     {"FID_INPUT_ISCD": "005930"}, tr_id="FHKST01010100")

    assert recorder.calls[0]["url"].startswith(base_info.VIRTUAL_SERVER)


# ======================================================================
# KISOverseasPostClient — 모의투자 시 주문 명시적 차단
# ======================================================================

def test_overseas_post_client_blocks_orders_in_paper_mode():
    client = KISOverseasPostClient(_FakeOverseasTokenMgr(is_paper=True))

    with pytest.raises(NotImplementedError):
        client.limit_buy_order("AAPL", 1, 100.0)
    with pytest.raises(NotImplementedError):
        client.market_buy_order("AAPL", 1, 100.0)
    with pytest.raises(NotImplementedError):
        client.limit_sell_order("AAPL", 1, 100.0)
    with pytest.raises(NotImplementedError):
        client.cancel_order("AAPL", "ORDNO1", 1)


def test_overseas_post_client_allows_orders_when_not_paper(monkeypatch):
    client = KISOverseasPostClient(_FakeOverseasTokenMgr(is_paper=False))

    recorder = _RecordingCall()
    monkeypatch.setattr(overseas_post_request.requests, "post", recorder)

    result = client.limit_buy_order("AAPL", 1, 100.0)

    assert result["rt_cd"] == "0"
    assert recorder.calls[0]["url"].startswith(base_info.REAL_SERVER)

