"""Load account data and apply execution-time environment overrides."""
from __future__ import annotations

from copy import deepcopy
import importlib
import os
from typing import Any


def _text(name: str, default: str = "", fallback: str | None = None) -> str:
    value = os.environ.get(name)
    if value is not None:
        return value.strip() or default
    if default:
        return default.strip()
    return os.environ.get(fallback, "").strip() if fallback else default


def _account_text(account_name: str, shared_name: str, default: str, fallback: str | None) -> str:
    """Resolve account-specific env, shared env, legacy env, then config default."""
    for env_name in (account_name, shared_name, fallback):
        if not env_name:
            continue
        value = os.environ.get(env_name)
        if value is not None:
            return value.strip() or default
    return default


def _value(name: str, default: Any, fallback: str | None = None) -> Any:
    raw = os.environ.get(name)
    if raw is None and fallback:
        raw = os.environ.get(fallback)
    if raw is None or not raw.strip():
        return default
    raw = raw.strip()
    if isinstance(default, bool):
        normalized = raw.lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
        raise ValueError(f"{name} must be a boolean value (true/false)")
    if isinstance(default, float):
        return float(raw)
    return raw


def get_account_config(account_id: str) -> dict[str, Any]:
    """Return an independent account config with runtime-only overrides applied."""
    account_module = importlib.import_module("j0_config.step02_fill_account_info")
    try:
        account = deepcopy(account_module.accounts[account_id])
    except KeyError as exc:
        raise KeyError(f"Unknown account_id: {account_id}") from exc

    prefix = {
        "kis_domestic": "KIS_DOMESTIC",
        "kis_overseas": "KIS_OVERSEAS",
        "bithumb_spot": "BITHUMB",
    }.get(account_id)
    if prefix is None:
        prefix = {
            "kis_domestic": "KIS_DOMESTIC",
            "kis_overseas": "KIS_OVERSEAS",
            "bithumb": "BITHUMB",
        }.get(account.get("broker_type"))
    if prefix is None:
        return account

    account_prefix = (
        f"KIS_{account_id.removeprefix('kis_').upper()}"
        if account.get("broker_type", "").startswith("kis_") else prefix
    )

    if prefix.startswith("KIS_"):
        account_number = account.get("account_number") or ""
        account["account_number"] = _account_text(
            f"{account_prefix}_ACCOUNT_NUMBER", f"{prefix}_ACCOUNT_NUMBER",
            str(account_number), "KIS_ACCOUNT_NUMBER",
        )
    if prefix.startswith("KIS_"):
        credentials = account.setdefault("credentials", {})
        for credential in ("api_key", "api_secret"):
            credentials[credential] = _account_text(
                f"{account_prefix}_{credential.upper()}",
                f"{prefix}_{credential.upper()}",
                str(credentials.get(credential) or ""),
                f"KIS_{credential.upper()}",
            )
        fees = account.setdefault("fees", {})
        for fee_name in ("commission_rate", "flat_fee", "minimum_fee", "minimum_order"):
            fees[fee_name] = _value(f"{prefix}_{fee_name.upper()}", fees.get(fee_name, 0.0))

    # Paper/live is an execution choice, not persistent account metadata.
    if prefix.startswith("KIS_"):
        account_specific_mode = os.environ.get(f"{account_prefix}_IS_PAPER")
        account["is_paper"] = _value(
            f"{prefix}_IS_PAPER",
            _value(f"{account_prefix}_IS_PAPER", True) if account_specific_mode is not None else True,
            "KIS_IS_PAPER",
        )
    return account




