"""Reusable parameter-space sampling helpers for tuning configurations."""
from __future__ import annotations


def _discrete_values(spec: dict):
    if spec["type"] == "categorical":
        return list(spec["choices"])

    low = spec["low"]
    high = spec["high"]
    step = spec.get("step")
    if step is None:
        return [low, high]

    values = []
    current = low
    while current <= high + 1e-12:
        values.append(round(current, 10))
        current += step
    if spec["type"] == "int":
        return [int(value) for value in values]
    return values


def get_optuna_params_for_specs(trial, param_specs: dict):
    """Sample a parameter mapping from Optuna according to its specifications."""
    sampled = {}
    for key, spec in param_specs.items():
        parameter_type = spec["type"]
        if parameter_type == "int":
            sampled[key] = trial.suggest_int(
                key, spec["low"], spec["high"], step=spec.get("step", 1)
            )
        elif parameter_type == "float":
            sampled[key] = trial.suggest_float(
                key, spec["low"], spec["high"], step=spec.get("step")
            )
        elif parameter_type == "categorical":
            sampled[key] = trial.suggest_categorical(key, spec["choices"])
        else:
            raise ValueError(f"Unsupported parameter type: {parameter_type}")
    return sampled


def get_grid_search_space_for_specs(param_specs: dict):
    """Convert a parameter specification mapping to discrete grid dimensions."""
    return {key: _discrete_values(spec) for key, spec in param_specs.items()}

