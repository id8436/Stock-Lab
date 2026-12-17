"""Common helpers for tuning scripts."""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Dict

import pandas as pd


def add_sys_paths(*paths: Path) -> None:
    """Add given paths to sys.path if missing."""
    for path in paths:
        p = str(path)
        if p not in sys.path:
            sys.path.insert(0, p)


def load_module_from_path(module_name: str, file_path: Path) -> ModuleType:
    """Load and return a module from an explicit file path."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"모듈 로드 실패: {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    """Write dict payload to UTF-8 JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2, default=str)


def extract_risk_params(
    params: Dict[str, Any],
    *,
    take_profit_key: str = "take_profit_percent",
    stop_loss_key: str = "stop_loss_percent",
    default_take_profit: float = 5.0,
    default_stop_loss: float = 3.0,
) -> tuple[float, float]:
    """Extract take-profit and stop-loss values in backtest-friendly format.

    Returns:
        (take_profit, stop_loss) where stop_loss is always negative.
    """
    take_profit = float(params.get(take_profit_key, default_take_profit))
    stop_loss = -abs(float(params.get(stop_loss_key, default_stop_loss)))
    return take_profit, stop_loss


def build_result_row(params: Dict[str, Any], final_krw: float, initial_krw: float, score: float) -> Dict[str, Any]:
    """Build a normalized tuning result row."""
    profit_rate = (final_krw - initial_krw) / initial_krw * 100
    return {
        **params,
        "final_krw": final_krw,
        "profit_rate": profit_rate,
        "score": score,
    }


def save_sorted_results_csv(results: list[Dict[str, Any]], csv_path: Path, sort_key: str = "score") -> pd.DataFrame:
    """Save result rows as sorted CSV and return sorted dataframe."""
    df = pd.DataFrame(results)
    if sort_key in df.columns:
        df = df.sort_values(sort_key, ascending=False)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    return df


def extract_best_params(best_result: Dict[str, Any]) -> Dict[str, Any]:
    """Extract pure parameter dict from result row."""
    return {
        k: v
        for k, v in best_result.items()
        if k not in {"final_krw", "profit_rate", "score"}
    }


def resolve_tuning_method(config_module) -> str:
    """Resolve tuning method name from config with backward-compatible default."""
    method = getattr(config_module, "TUNING_METHOD", "optuna")
    return str(method).strip().lower()


def sample_random_params_from_specs(param_specs: Dict[str, Dict[str, Any]], rng: random.Random) -> Dict[str, Any]:
    """Sample random params from PARAM_SPECS-style config."""
    params = {}
    for key, spec in param_specs.items():
        ptype = spec.get("type")
        if ptype == "int":
            low = int(spec["low"])
            high = int(spec["high"])
            step = int(spec.get("step", 1))
            count = ((high - low) // step) + 1
            params[key] = low + step * rng.randrange(count)
        elif ptype == "float":
            low = float(spec["low"])
            high = float(spec["high"])
            step = spec.get("step")
            if step is None:
                params[key] = rng.uniform(low, high)
            else:
                step = float(step)
                count = int(round((high - low) / step)) + 1
                params[key] = round(low + step * rng.randrange(count), 10)
        elif ptype == "categorical":
            choices = list(spec["choices"])
            params[key] = rng.choice(choices)
        else:
            raise ValueError(f"지원하지 않는 파라미터 타입: {ptype} ({key})")
    return params

