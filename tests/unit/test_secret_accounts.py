"""Tests for account-scoped secret configuration and broker selection."""
from j0_config import step02_fill_account_info, secret
from j0_config.infrastructure.runtime_config import get_account_config
from j3_infrastructure.broker_catalog import create_account_broker, create_market_runtime
from j3_infrastructure import broker_catalog

def test_local_secret_contains_raw_credentials_only():
    assert isinstance(secret.KIS_DOMESTIC_API_KEY, str)
    assert isinstance(secret.KIS_DOMESTIC_API_SECRET, str)
    assert not hasattr(secret, "LOCAL_CONFIG")
    assert not hasattr(secret, "accounts")
    assert step02_fill_account_info.accounts["kis_domestic"]["credentials"]["api_key"] == secret.KIS_DOMESTIC_API_KEY
    assert not hasattr(step02_fill_account_info, "get_account_config")
    assert not hasattr(step02_fill_account_info, "TOKEN_CACHE_DIR_PATH")
    assert "is_paper" not in step02_fill_account_info.accounts["kis_domestic"]


def test_overseas_kis_keys_default_to_domestic_pair_when_not_separately_set():
    overseas = get_account_config("kis_overseas")["credentials"]
    assert overseas["api_key"] == (secret.KIS_OVERSEAS_API_KEY or secret.KIS_DOMESTIC_API_KEY)
    assert overseas["api_secret"] == (secret.KIS_OVERSEAS_API_SECRET or secret.KIS_DOMESTIC_API_SECRET)


def test_bithumb_credentials_do_not_fall_back_to_kis_environment(monkeypatch):
    monkeypatch.setenv("KIS_API_KEY", "wrong-kis-key")
    monkeypatch.setenv("KIS_API_SECRET", "wrong-kis-secret")
    monkeypatch.setenv("BITHUMB_API_KEY", "wrong-bithumb-key")
    monkeypatch.setenv("BITHUMB_API_SECRET", "wrong-bithumb-secret")

    account_id = next(
        name for name, account in step02_fill_account_info.accounts.items()
        if account.get("broker_type") == "bithumb"
    )
    credentials = get_account_config(account_id)["credentials"]

    assert credentials["api_key"] == secret.BITHUMB_API_KEY
    assert credentials["api_secret"] == secret.BITHUMB_API_SECRET


def test_secret_accounts_cover_each_supported_market():
    assert step02_fill_account_info.accounts["kis_domestic"]["broker_type"] == "kis_domestic"
    assert step02_fill_account_info.accounts["kis_overseas"]["payment_currency"] == "USD"
    assert step02_fill_account_info.accounts["bithumb_spot"]["broker_type"] == "bithumb"


def test_get_account_config_returns_an_independent_copy():
    original_rate = step02_fill_account_info.accounts["kis_domestic"]["fees"]["commission_rate"]
    account = get_account_config("kis_domestic")
    account["fees"]["commission_rate"] = -1
    assert step02_fill_account_info.accounts["kis_domestic"]["fees"]["commission_rate"] == original_rate


def test_market_runtime_passes_account_id_to_broker_factory():
    class FakeBroker:
        def __init__(self, account_id=None):
            self.account_id = account_id

    broker = create_market_runtime({"broker": FakeBroker, "account_id": "kis_overseas"})
    assert broker.account_id == "kis_overseas"


def test_account_broker_without_account_id_remains_compatible():
    class LegacyBroker:
        def __init__(self):
            self.created = True

    broker = create_account_broker({"broker": LegacyBroker})
    assert broker.created is True


def test_market_runtime_selects_broker_from_secret_account(monkeypatch):
    monkeypatch.setattr(
        broker_catalog,
        "_build_instance",
        lambda target, **kwargs: (target, kwargs),
    )

    broker_class, kwargs = create_market_runtime({"account_id": "kis_domestic"})

    assert broker_class.__name__ == "KISBroker"
    assert kwargs == {"account_id": "kis_domestic"}




