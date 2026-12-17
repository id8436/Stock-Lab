"""Load local fixed-ratio settings and build step-specific account profiles."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import importlib.util
import math
from pathlib import Path
import sys
from types import ModuleType
from typing import Any, Mapping

STRATEGY_DIR = Path(__file__).resolve().parent
PERSONAL_DATA_DIR = STRATEGY_DIR / "personal_data"
PERSONAL_DATA_EXAMPLE_DIR = STRATEGY_DIR / "personal_data_example"
CONFIG_PATH = PERSONAL_DATA_DIR / "test_config.py"
TUNING_CONFIG_PATH = PERSONAL_DATA_DIR / "tuning_config.py"
TRADING_CONFIG_PATH = PERSONAL_DATA_DIR / "trading_config.py"
DATABASE_PATH = PERSONAL_DATA_DIR / "data" / "backtest_data.db"
BACKTEST_RESULTS_DIR = PERSONAL_DATA_DIR / "backtest_results"
TUNING_RESULTS_DIR = PERSONAL_DATA_DIR / "tuning_results"
ANALYSIS_RESULTS_DIR = PERSONAL_DATA_DIR / "analysis_results"
TRADING_LOGS_DIR = PERSONAL_DATA_DIR / "trading_logs"
TRADING_STATE_DIR = PERSONAL_DATA_DIR / "state"

_PERSONAL_SETTINGS: ModuleType | None = None
_TUNING_SETTINGS: ModuleType | None = None
_TRADING_SETTINGS: ModuleType | None = None


def load_personal_settings(*, reload: bool = False) -> ModuleType:
    """Load test/backtest settings, falling back to the tracked example."""
    global _PERSONAL_SETTINGS
    if _PERSONAL_SETTINGS is not None and not reload:
        return _PERSONAL_SETTINGS
    source_path = CONFIG_PATH
    if not source_path.is_file():
        source_path = PERSONAL_DATA_EXAMPLE_DIR / "test_config_example.py"
    module = _load_settings_module("_rebalancing_fixed_test_settings", source_path)
    _PERSONAL_SETTINGS = module
    return module


def load_tuning_settings(*, reload: bool = False) -> ModuleType:
    """Load user tuning options, falling back to the tracked example."""
    global _TUNING_SETTINGS
    if _TUNING_SETTINGS is not None and not reload:
        return _TUNING_SETTINGS
    source_path = TUNING_CONFIG_PATH
    if not source_path.is_file():
        source_path = PERSONAL_DATA_EXAMPLE_DIR / "tuning_config_example.py"
    module = _load_settings_module("_rebalancing_fixed_tuning_settings", source_path)
    _TUNING_SETTINGS = module
    return module


def load_trading_settings(*, reload: bool = False) -> ModuleType:
    """Load user trading runtime options, falling back to the tracked example."""
    global _TRADING_SETTINGS
    if _TRADING_SETTINGS is not None and not reload:
        return _TRADING_SETTINGS
    source_path = TRADING_CONFIG_PATH
    if not source_path.is_file():
        source_path = PERSONAL_DATA_EXAMPLE_DIR / "trading_config_example.py"
    module = _load_settings_module("_rebalancing_fixed_trading_settings", source_path)
    _TRADING_SETTINGS = module
    return module


def _load_settings_module(module_name: str, source_path: Path) -> ModuleType:
    if not source_path.is_file():
        raise FileNotFoundError(f"전략 설정 파일을 찾을 수 없습니다: {source_path}")

    spec = importlib.util.spec_from_file_location(module_name, source_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"사용자 설정을 불러올 수 없습니다: {source_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _get_broker_class(broker_type: str):
    if broker_type == "kis_domestic":
        from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker

        return KISBroker
    if broker_type == "kis_overseas":
        from j1_data_pipeline.phase01_trading_engine.KIS.overseas_client import KISOverseasBroker

        return KISOverseasBroker
    if broker_type == "bithumb":
        from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker

        return BithumbBroker
    raise ValueError(f"지원하지 않는 계좌 broker_type입니다: {broker_type!r}")


def _resolve_private_account(
    local_profile: Mapping[str, Any],
    account_name: str,
    *,
    account_id: Any,
    config_file: str = "test_config.py",
    allow_example_account: bool = False,
):
    """Resolve a selected J0 account and verify it matches the strategy profile."""
    from j0_config.infrastructure.runtime_config import get_account_config

    if not isinstance(account_id, str) or not account_id.strip():
        raise ValueError(
            f"{account_name}: personal_data/{config_file}에 J0 계좌의 account_id를 지정하세요."
        )
    account_id = account_id.strip()
    if account_id.startswith("REPLACE_"):
        if allow_example_account:
            required_hints = ("market", "broker_type", "payment_currency")
            if any(not local_profile.get(field) for field in required_hints):
                raise ValueError(
                    f"{account_name}: 예제 설정에는 {', '.join(required_hints)}가 필요합니다."
                )
            return account_id, {
                "market": local_profile["market"],
                "broker_type": local_profile["broker_type"],
                "payment_currency": local_profile["payment_currency"],
                "fees": {},
            }
        raise ValueError(
            f"{account_name}: personal_data/{config_file}의 예제 account_id를 실제 J0 계좌 ID로 바꾸세요."
        )
    private_account = get_account_config(account_id)
    for field in ("market", "broker_type", "payment_currency"):
        expected = local_profile.get(field)
        if expected and private_account.get(field) != expected:
            raise ValueError(
                f"{account_name}: 지정한 J0 account_id={account_id!r}의 {field}는 "
                f"{private_account.get(field)!r}이며 설정값 {expected!r}과 다릅니다."
            )
    return account_id, private_account


def _validate_profile(
    account_name: str, account: Mapping[str, Any], *, allow_zero_weights: bool = False
) -> list[str]:
    rebalance = account["rebalance"]
    weights = rebalance.get("target_weights", {})
    if not weights or any(not isinstance(ticker, str) or not ticker.strip() for ticker in weights):
        raise ValueError(f"{account_name}: target_weights에는 종목 코드가 하나 이상 필요합니다.")
    numeric_weights = [float(weight) for weight in weights.values()]
    if any(
        not math.isfinite(weight) or weight < 0 or (weight == 0 and not allow_zero_weights)
        for weight in numeric_weights
    ):
        requirement = "0 이상" if allow_zero_weights else "양수"
        raise ValueError(f"{account_name}: 목표 비중은 모두 유한한 {requirement} 값이어야 합니다.")
    if abs(sum(numeric_weights) - 1.0) > 1e-8:
        raise ValueError(f"{account_name}: 목표 비중 합은 1.0이어야 합니다.")

    invested_ratio = float(rebalance.get("invested_ratio", 1.0))
    if not math.isfinite(invested_ratio) or not 0.0 <= invested_ratio <= 1.0:
        raise ValueError(f"{account_name}: invested_ratio는 0.0~1.0이어야 합니다.")
    rebalance["invested_ratio"] = invested_ratio
    min_order_amount = float(rebalance.get("min_order_amount", 0.0))
    if not math.isfinite(min_order_amount) or min_order_amount < 0:
        raise ValueError(f"{account_name}: min_order_amount는 0 이상의 유한한 값이어야 합니다.")
    rebalance["min_order_amount"] = min_order_amount
    return list(weights)


def _validate_data_period(settings: ModuleType) -> None:
    try:
        start = datetime.strptime(settings.START_TIME, "%Y-%m-%d %H:%M:%S")
        end = datetime.strptime(settings.END_TIME, "%Y-%m-%d %H:%M:%S")
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("START_TIME/END_TIME은 YYYY-MM-DD HH:MM:SS 형식이어야 합니다.") from exc
    if start > end:
        raise ValueError("START_TIME은 END_TIME보다 늦을 수 없습니다.")
    timeframe = getattr(settings, "COLLECT_TIMEFRAME", None)
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ValueError("COLLECT_TIMEFRAME은 비어 있지 않은 문자열이어야 합니다.")


def build_backtest_accounts(settings: Any = None) -> dict[str, dict[str, Any]]:
    """Resolve selected local profiles against private J0 account metadata."""
    settings = settings or load_personal_settings()
    _validate_data_period(settings)
    accounts: dict[str, dict[str, Any]] = {}
    for account_name, local_profile in settings.ACCOUNTS.items():
        backtest = local_profile.get("backtest", {})
        if not backtest.get("enabled", True):
            continue
        account_id, private_account = _resolve_private_account(
            local_profile,
            account_name,
            account_id=local_profile.get("account_id"),
            allow_example_account=True,
        )
        broker_type = private_account.get("broker_type")
        rebalance = deepcopy(local_profile["rebalance"])
        tickers = _validate_profile(account_name, {"rebalance": rebalance})
        budget = float(backtest["budget"])
        if not math.isfinite(budget) or budget <= 0:
            raise ValueError(f"{account_name}: budget은 0보다 큰 유한한 값이어야 합니다.")

        account = {
            "market": private_account["market"],
            "broker": _get_broker_class(broker_type),
            "account_id": account_id,
            "payment_currency": private_account["payment_currency"],
            "fees": deepcopy(private_account.get("fees", {})),
            "budget": budget,
            "rebalance": rebalance,
            "buy_watch_tickers": tickers,
            "sell_watch_tickers": tickers,
            "max_holdings": len(tickers),
        }
        accounts[account_name] = account
    if not accounts:
        raise ValueError("백테스트가 활성화된 계좌가 없습니다. personal_data/test_config.py를 확인하세요.")
    return accounts


def _merge_dicts(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    merged = deepcopy(dict(base))
    for key, value in overrides.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), Mapping):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def build_trading_profiles(
    settings: Any = None, trading_settings: Any = None
) -> dict[str, dict[str, Any]]:
    """Resolve J0-keyed trading accounts and inherit settings by strategy profile name."""
    settings = settings or load_personal_settings()
    trading_settings = trading_settings or load_trading_settings()
    trading_accounts = getattr(trading_settings, "TRADING_ACCOUNTS", {})
    if not isinstance(trading_accounts, Mapping):
        raise ValueError("trading_config.py의 TRADING_ACCOUNTS는 거래 프로필별 dict여야 합니다.")
    profiles: dict[str, dict[str, Any]] = {}
    account_ids_by_market: dict[str, str] = {}
    for trading_profile_name, trading in trading_accounts.items():
        if not isinstance(trading, Mapping):
            raise ValueError(f"거래 프로필 {trading_profile_name!r} 설정은 dict여야 합니다.")
        if not trading.get("enabled", True):
            continue
        strategy_account = trading.get("strategy_account")
        if not isinstance(strategy_account, str) or strategy_account not in settings.ACCOUNTS:
            raise ValueError(
                f"거래 프로필 {trading_profile_name!r}: strategy_account를 test_config.py ACCOUNTS의 "
                "계좌명으로 지정하세요."
            )
        local_profile = settings.ACCOUNTS[strategy_account]
        j0_account_name = trading.get("j0_account_name")
        if not isinstance(j0_account_name, str) or not j0_account_name.strip():
            raise ValueError(
                f"거래 프로필 {trading_profile_name!r}: trading_config.py에 J0 계좌명 "
                "j0_account_name을 지정하세요 (예: 'kis_ISA')."
            )
        account_id, private_account = _resolve_private_account(
            local_profile,
            strategy_account,
            account_id=j0_account_name,
            config_file="trading_config.py",
        )
        market = str(private_account["market"])
        enable_crypto = getattr(
            trading_settings,
            "ENABLE_CRYPTO_PROFILE",
            getattr(settings, "ENABLE_CRYPTO_PROFILE", False),
        )
        if market == "CRYPTO" and not bool(enable_crypto):
            continue
        if market in profiles:
            raise ValueError(
                f"시장 {market}가 여러 계좌({account_ids_by_market[market]}, {account_id})에 연결됐습니다."
            )

        rebalance = _merge_dicts(
            local_profile["rebalance"], trading.get("rebalance_overrides", {})
        )
        rebalance["max_order_amount"] = float(
            trading.get(
                "max_order_amount", getattr(trading_settings, "MAX_ORDER_AMOUNT", 1_000_000)
            )
        )
        if not math.isfinite(rebalance["max_order_amount"]) or rebalance["max_order_amount"] <= 0:
            raise ValueError(f"{strategy_account}: max_order_amount는 0보다 큰 유한한 값이어야 합니다.")
        tickers = _validate_profile(strategy_account, {"rebalance": rebalance}, allow_zero_weights=True)
        shadow_budget = float(trading.get("shadow_budget", 0.0))
        if not math.isfinite(shadow_budget) or shadow_budget <= 0:
            raise ValueError(f"{strategy_account}: shadow_budget은 0보다 큰 유한한 값이어야 합니다.")
        profile = {
            "account_id": account_id,
            "shadow_budget": shadow_budget,
            "tickers": tickers,
            "max_holdings": len(tickers),
            "rebalance": rebalance,
        }
        profiles[market] = profile
        account_ids_by_market[market] = account_id
    if not profiles:
        raise ValueError("실행이 활성화된 거래 계좌가 없습니다. personal_data/trading_config.py를 확인하세요.")
    return profiles









