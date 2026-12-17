"""Copy this file to personal_data/tuning_config.py and customize it."""

# Search: optuna/random use N_TRIALS; grid runs every combination.
TUNING_METHOD = "optuna"
N_TRIALS = 100
RANDOM_SEED = 42
SAVE_OPTUNA_DB = False
ENABLE_PER_ACCOUNT_TUNING = True
PER_ACCOUNT_TRIALS = None  # None means use N_TRIALS.

# Enable only if you want to search allocation weights as well as strategy knobs.
# Starting weights are taken from test_config.py; do not copy them here.
TUNE_TARGET_WEIGHTS = False
WEIGHT_LOGIT_LOW = -0.75
WEIGHT_LOGIT_HIGH = 0.75

SCORE_LABEL = "최종 평가액 / 초기자산"
STUDY_NAME = "portfolio_rebalancing_fixed"
FINAL_BACKTEST_METHOD = "portfolio_rebalancing"
FINAL_BACKTEST_VERBOSE = False
AUTO_OPEN_OPTUNA_REPORT_HTML = False
AUTO_OPEN_TUNING_OVERVIEW_HTML = False
AUTO_OPEN_BEST_BACKTEST_HTML = False

# Validation and training windows are [start, end); fit them within test_config dates.
TUNING_PERIOD = {"value": 5, "unit": "month"}
VALIDATION_PERIOD = {"value": 1, "unit": "month"}
TRAINING_START_TIME = "2026-04-01 00:00:00"
TRAINING_CUTOFF_TIME = "2026-09-01 00:00:00"
VALIDATION_END_TIME = "2026-10-01 00:00:00"
ENABLE_FIXED_VALIDATION = True
ENABLE_WALK_FORWARD = False
WALK_FORWARD_TRAINING_PERIOD = {"value": 3, "unit": "month"}
WALK_FORWARD_TEST_PERIOD = {"value": 1, "unit": "month"}
WALK_FORWARD_TRIALS = N_TRIALS
AUTO_COLLECT_MISSING_DATA = True

# Record price periods already inspected or used for decisions. These won't count
# as independent holdout/WFO periods in reports.
INSPECTED_DATA_RANGES = [
    {"start_time": "2026-04-01 00:00:00", "end_time": "2026-10-05 23:59:59"},
]

# Search ranges for rebalancing parameters. Weekly schedule is fixed by this strategy.
BASE_PARAM_SPECS = {
    "invested_ratio": {"type": "float", "low": 0.80, "high": 1.00, "step": 0.05},
    "trigger_mode": {"type": "categorical", "choices": ["time"]},
    "schedule_unit": {"type": "categorical", "choices": ["week"]},
    "schedule_interval": {"type": "int", "low": 1, "high": 1, "step": 1},
    "drift_threshold_pct": {"type": "float", "low": 5.0, "high": 5.0, "step": 1.0},
    "both_policy": {"type": "categorical", "choices": ["any"]},
}

