import pandas as pd
import pytest

from j4_do_strategies.rebalancing_fixed import step07_tunning_config as config
from j3_infrastructure.tuning import build_parameter_impact_tables
from j4_do_strategies.rebalancing_fixed.config_runtime import load_personal_settings
from j3_infrastructure import (
    build_validation_windows,
    build_walk_forward_windows,
    overlaps_previously_inspected_period,
    validation_window_is_complete,
)


@pytest.fixture(autouse=True)
def enable_weight_search_for_weight_search_tests(monkeypatch):
    monkeypatch.setattr(config, "TUNE_TARGET_WEIGHTS", True)


def test_explicit_date_config_fits_holdout_and_three_non_independent_wfo_tests():
    settings = load_personal_settings()
    data_start = settings.START_TIME
    data_end = settings.END_TIME
    inspected_ranges = config.INSPECTED_DATA_RANGES

    holdout = build_validation_windows(
        start_time=data_start,
        end_time=data_end,
        tuning_period=config.TUNING_PERIOD,
        validation_period=config.VALIDATION_PERIOD,
        training_start_time=config.TRAINING_START_TIME,
        training_cutoff_time=config.TRAINING_CUTOFF_TIME,
        validation_end_time=config.VALIDATION_END_TIME,
    )
    assert holdout["split_mode"] == "absolute_dates"
    assert holdout["training_start"] == pd.Timestamp(config.TRAINING_START_TIME)
    assert holdout["training_end_exclusive"] == pd.Timestamp(config.TRAINING_CUTOFF_TIME)
    assert holdout["validation_end_exclusive"] == pd.Timestamp("2026-10-01")
    assert validation_window_is_complete(
        holdout["validation_end_exclusive"], now="2026-10-11 00:00:00"
    )
    assert overlaps_previously_inspected_period(
        holdout["validation_start"],
        holdout["validation_end_exclusive"],
        inspected_ranges,
    )

    wfo_windows = build_walk_forward_windows(
        start_time=data_start,
        end_time=data_end,
        training_period=config.WALK_FORWARD_TRAINING_PERIOD,
        test_period=config.WALK_FORWARD_TEST_PERIOD,
    )
    assert len(wfo_windows) == 3
    assert [window["test_start"] for window in wfo_windows] == list(
        pd.to_datetime(["2026-07-01", "2026-08-01", "2026-09-01"])
    )
    assert wfo_windows[-1]["test_end_exclusive"] == pd.Timestamp("2026-10-01")
    assert all(
        overlaps_previously_inspected_period(
            window["test_start"], window["test_end_exclusive"], inspected_ranges
        )
        for window in wfo_windows
    )


def test_tuning_keeps_rebalance_schedule_fixed_to_once_weekly():
    specs = config.configure_account_tuning({"AAA": 0.5, "BBB": 0.5})

    assert specs["trigger_mode"]["choices"] == ["time"]
    assert specs["schedule_unit"]["choices"] == ["week"]
    assert specs["schedule_interval"]["low"] == specs["schedule_interval"]["high"] == 1
    assert specs["both_policy"]["choices"] == ["any"]
    assert specs["drift_threshold_pct"]["low"] == specs["drift_threshold_pct"]["high"] == 5.0


def test_zero_weight_logits_preserve_configured_target_weights():
    config.configure_account_tuning({"AAA": 0.6, "BBB": 0.4})

    decoded = config.decode_tuned_params(
        {
            "invested_ratio": 0.95,
            "weight_logit__AAA": 0.0,
        }
    )

    assert decoded["target_weights"] == pytest.approx({"AAA": 0.6, "BBB": 0.4})
    assert sum(decoded["target_weights"].values()) == pytest.approx(1.0)
    assert "weight_logit__AAA" not in decoded


def test_weight_parameter_changes_allocation_without_violating_simplex():
    config.configure_account_tuning({"AAA": 0.6, "BBB": 0.4})

    weights = config.decode_tuned_params({"weight_logit__AAA": 0.5})["target_weights"]

    assert weights["AAA"] > 0.6
    assert weights["BBB"] < 0.4
    assert sum(weights.values()) == pytest.approx(1.0)
    assert all(0.0 <= weight <= 1.0 for weight in weights.values())


def test_account_specs_create_one_weight_dimension_per_free_ticker():
    specs = config.configure_account_tuning({"AAA": 0.6, "BBB": 0.3, "CCC": 0.1})

    assert "weight_logit__AAA" in specs
    assert "weight_logit__BBB" in specs
    assert "weight_logit__CCC" not in specs


def test_fixed_weight_mode_excludes_weight_dimensions_and_preserves_baseline(monkeypatch):
    monkeypatch.setattr(config, "TUNE_TARGET_WEIGHTS", False)
    baseline = {"AAA": 0.2, "BBB": 0.2, "CCC": 0.2, "DDD": 0.2, "EEE": 0.2}

    specs = config.configure_account_tuning(baseline)
    decoded = config.decode_tuned_params({"invested_ratio": 0.9})
    trial_frame = config.add_target_weight_columns(pd.DataFrame({"value": [1.0]}), baseline)
    report_specs = config.get_report_param_specs([baseline])

    assert not any(name.startswith("weight_logit__") for name in specs)
    assert decoded["target_weights"] == baseline
    assert list(trial_frame.columns) == ["value"]
    assert not any(name.startswith("target_weight__") for name in report_specs)


def test_objective_is_final_account_value_as_percentage_of_initial_capital():
    assert config.calculate_objective(1_349_200, 1_000_000) == pytest.approx(134.92)
    assert config.calculate_objective(650_000, 1_000_000) == pytest.approx(65.0)
    assert config.calculate_objective_from_result({
        "per_account": {"test": {"initial": 1_000_000, "final": 1_349_200}}
    }) == pytest.approx(134.92)


def test_trial_frame_exports_normalized_ticker_weights():
    config.configure_account_tuning({"AAA": 0.6, "BBB": 0.4})
    trials = pd.DataFrame({
        "value": [1.0, 2.0],
        "params_weight_logit__AAA": [0.0, 0.5],
    })

    enriched = config.add_target_weight_columns(trials, ["AAA", "BBB"])

    assert enriched["target_weight__AAA"].iloc[0] == pytest.approx(0.6)
    assert enriched["target_weight__BBB"].iloc[0] == pytest.approx(0.4)
    assert enriched.loc[1, "target_weight__AAA"] > enriched.loc[0, "target_weight__AAA"]
    assert (
        enriched["target_weight__AAA"] + enriched["target_weight__BBB"]
    ).tolist() == pytest.approx([1.0, 1.0])


def test_weight_impact_groups_nearby_values_in_five_percentage_point_bins():

    _, impacts, _, _ = build_parameter_impact_tables(
        pd.DataFrame({
            "score_pct": [1.0, 2.0, 3.0, 4.0],
            "target_weight__AAA": [0.10, 0.11, 0.13, 0.16],
        }),
        {
            "target_weight__AAA": {
                "type": "float",
                "low": 0.0,
                "high": 1.0,
                "summary_bin_width": 0.05,
            }
        },
        account_label="test",
    )

    bins = impacts.set_index("target_weight__AAA")["trials"].to_dict()
    assert bins == {"0.10–0.15": 3, "0.15–0.20": 1}

