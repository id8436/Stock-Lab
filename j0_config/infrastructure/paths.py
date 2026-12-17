"""Resolve local-only runtime paths independently from account data."""
from __future__ import annotations

import importlib
import os
from pathlib import Path
import re
import sys
from types import ModuleType

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]
_STEP02_INFO_PATH = _PACKAGE_ROOT / "step02_fill_account_info.py"
_LOCAL_INFO_MODULE: ModuleType | None = None


def _local_info() -> ModuleType | None:
    """Load optional, gitignored path overrides without requiring the file."""
    global _LOCAL_INFO_MODULE
    if _LOCAL_INFO_MODULE is not None:
        return _LOCAL_INFO_MODULE
    imported_module = sys.modules.get("j0_config.step02_fill_account_info")
    if isinstance(imported_module, ModuleType):
        _LOCAL_INFO_MODULE = imported_module
        return imported_module
    if not _STEP02_INFO_PATH.is_file():
        return None

    module = importlib.import_module("j0_config.step02_fill_account_info")
    _LOCAL_INFO_MODULE = module
    return module


def get_step02_account_info_module() -> ModuleType:
    """Load the machine-local step02 account metadata module."""
    module = _local_info()
    if module is None:
        raise FileNotFoundError(
            f"Local account settings not found: {_STEP02_INFO_PATH}. "
            "Copy step02_fill_account_info_example.py to step02_fill_account_info.py."
        )
    return module


def get_token_cache_dir() -> Path:
    """Return the private directory used for short-lived broker token caches."""
    default = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "coin" / "personal_data"
    return default.resolve()


def get_token_cache_path(account_id: str | None = None) -> Path:
    """Create and return a token-cache filename scoped to an account."""
    cache_dir = get_token_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_account_id = re.sub(r"[^A-Za-z0-9_.-]", "_", account_id or "")
    filename = f"kis_token_cache_{safe_account_id}.json" if safe_account_id else "kis_token_cache.json"
    return cache_dir / filename









