"""Fixed-ratio portfolio rebalancing tuning configuration.

Shared sampling helpers live in j3_infrastructure.tuning.parameter_specs;
this file defines only parameters meaningful to the rebalancing strategy.
"""
from __future__ import annotations

from math import exp, isfinite, log

from j3_infrastructure.tuning import parameter_specs as base_config
from j4_do_strategies.rebalancing_fixed.config_runtime import load_tuning_settings

# ========================== 기본값: 탐색 ==========================
# 사용자별 값은 personal_data/tuning_config.py에서 설정하며, 아래 기본값을 덮어씁니다.
# 탐색 방법: "optuna" 또는 "random"은 N_TRIALS만큼, "grid"는 모든 조합을 실행합니다.
# Grid는 조합 수가 매우 커질 수 있으며 N_TRIALS로 제한되지 않습니다.
TUNING_METHOD = "optuna"
# Optuna/Random의 계좌별 trial 수. CLI --trials로 한 번의 실행만 덮어쓸 수 있습니다.
# 현재 계좌가 3개이므로 기본값 100이면 본 튜닝만 최대 300회 실행됩니다.
N_TRIALS = 100
# False: step01_config.py의 target_weights 고정. True: 종목별 비중도 탐색(종목 수가 많을수록 탐색 공간 증가).
# True일 때 기준 target_weights는 모든 종목 비중이 양수이고 합계가 1.0이어야 합니다.
TUNE_TARGET_WEIGHTS = False
# 화면/보고서에 표시할 점수 이름일 뿐, 점수 계산에는 영향이 없습니다.
# 실제 점수 = 종료 시 계좌 평가액 ÷ 초기 자산 × 100; 100%는 손익분기입니다.
SCORE_LABEL = "최종 평가액 / 초기자산"
# 결과 폴더 및 Optuna study 이름의 접두사. 간단한 영문/숫자 이름을 권장합니다.
STUDY_NAME = "portfolio_rebalancing_fixed"
# Random search 재현용 시드. 현재 Optuna 샘플러는 이 값을 사용하지 않습니다.
RANDOM_SEED = 42
# True: 각 Optuna study를 해당 실행 결과 폴더의 SQLite 파일에 저장합니다.
# 같은 폴더와 study 이름으로 다시 실행해야 기존 study를 이어서 읽을 수 있습니다.
SAVE_OPTUNA_DB = False
# 계좌별 독립 튜닝 여부. 통화(KRW/USD)가 다른 계좌의 점수를 섞지 않으므로 반드시 True여야 합니다.
ENABLE_PER_ACCOUNT_TUNING = True
# None이면 N_TRIALS 사용; 양의 정수를 지정하면 모든 계좌의 Optuna/Random trial 수를 따로 지정합니다.
PER_ACCOUNT_TRIALS = None
# 생성한 HTML 보고서를 기본 브라우저에서 자동으로 열지 여부(자동/원격 실행에서는 False 권장).
AUTO_OPEN_OPTUNA_REPORT_HTML = False
AUTO_OPEN_TUNING_OVERVIEW_HTML = False
AUTO_OPEN_BEST_BACKTEST_HTML = False
# 공통 튜닝 API 호환 설정. 이 예제는 전용 고정비율 실행기를 직접 사용하므로 변경하지 마세요.
FINAL_BACKTEST_METHOD = "portfolio_rebalancing"
# 최적 파라미터 백테스트의 상세 로그 출력 여부.
FINAL_BACKTEST_VERBOSE = False

# ===================== 기본값: 기간/데이터 =====================
# 아래 기간은 step01_config.py의 start_time/end_time으로 지정한 전체 범위 안에 모두 들어야 합니다.
# 기간 단위는 양의 정수와 명시적 단위로 작성합니다(허용: minute/hour/day/week/month).
# 예: {'value': 1, 'unit': 'month'}. '1m'처럼 분/월이 모호한 표기는 사용할 수 없습니다.
# 아래 세 날짜가 지정되면 해당 절대 날짜가 TUNING_PERIOD/VALIDATION_PERIOD보다 우선합니다.
# 날짜 형식은 YYYY-MM-DD HH:MM:SS, 시간대 없는 프로젝트 로컬 시각입니다.
# START는 포함, CUTOFF는 제외(그 시각부터 검증), VALIDATION_END도 제외합니다.
# TRAINING_START_TIME=None이면 step01_config.py의 start_time, CUTOFF=None이면 시작+TUNING_PERIOD,
# VALIDATION_END_TIME=None이면 cutoff+VALIDATION_PERIOD로 계산합니다.
# 현재 예시는 4/1~8/31 훈련, 9/1~9/30 검증이며 설정 데이터(4/1~10/5) 범위 안에 있습니다.
# collect_timeframe(OHLCV 봉 간격)과는 별개입니다. WFO는 아래 별도 기간 설정을 사용합니다.
TUNING_PERIOD = {"value": 5, "unit": "month"}
VALIDATION_PERIOD = {"value": 1, "unit": "month"}
TRAINING_START_TIME = "2026-04-01 00:00:00"
TRAINING_CUTOFF_TIME = "2026-09-01 00:00:00"
VALIDATION_END_TIME = "2026-10-01 00:00:00"
# 고정 홀드아웃을 사용할지 여부. False면 전체 기간으로 튜닝하고 별도 홀드아웃은 실행하지 않습니다.
ENABLE_FIXED_VALIDATION = True
# True로 켜면 아래 기간마다 다시 튜닝합니다. 테스트 점수는 강건성 평가 전용이며 최종 파라미터 선택에 쓰지 않습니다.
# 현재 데이터에서는 7/8/9월 테스트 3구간이며,
# 기본 trial 수 기준 추가로 계좌 3개 × 구간 3개 × 100회 = 최대 900회 튜닝하므로 비용에 유의하세요.
# CLI의 --walk-forward / --no-walk-forward로 한 번의 실행만 덮어쓸 수도 있습니다.
ENABLE_WALK_FORWARD = False
# 각 WFO 구간의 직전 훈련 기간. 구간마다 이 기간의 과거 데이터만으로 파라미터를 고릅니다.
WALK_FORWARD_TRAINING_PERIOD = {"value": 3, "unit": "month"}
# 각 WFO 테스트 기간. 연속 구간은 겹치지 않으며, 데이터 끝에 다 못 들어가는 부분 구간은 생략됩니다.
WALK_FORWARD_TEST_PERIOD = {"value": 1, "unit": "month"}
# 각 WFO 훈련 구간의 계좌별 Optuna/Random 탐색 횟수. Grid는 모든 조합을 실행합니다.
# CLI --walk-forward-trials로 한 번의 실행만 덮어쓸 수 있습니다.
WALK_FORWARD_TRIALS = N_TRIALS
# True면 누락된 데이터가 있을 때 이 전략의 step02_collect_data.py를 호출해 외부 API로 수집하고 SQLite에 저장합니다.
# 네트워크/API 호출 없이 실행하려면 step08_run_tuning.py에 --offline을 지정하세요.
AUTO_COLLECT_MISSING_DATA = True

# 이미 가격을 확인하거나 튜닝/의사결정에 사용한 기간(양 끝 포함)을 모두 기록합니다.
# 홀드아웃/WFO 테스트와 겹치면 보고서에 비독립 구간으로 표시됩니다. 독립성 표시를 위해 기록을 지우지 마세요.
INSPECTED_DATA_RANGES = [
	{"start_time": "2026-04-01 00:00:00",
     "end_time": "2026-10-05 23:59:59"},
]

# 기준 target_weights에 곱할 종목별 로그 비율 변화량(로그잇) 범위입니다. TUNE_TARGET_WEIGHTS=True일 때 사용합니다.
# 마지막 종목은 기준 비중으로 고정하고 나머지 종목마다 로그잇을 하나씩 탐색합니다.
# exp(logit)을 기준 비중에 곱한 뒤 정규화하므로 최종 비중 합계는 항상 1.0입니다.
# ±0.75는 정규화 전 기준 대비 약 exp(±0.75), 즉 0.47~2.12배 범위입니다.
WEIGHT_LOGIT_LOW = -0.75
WEIGHT_LOGIT_HIGH = 0.75

# 탐색할 리밸런싱 파라미터 기본값입니다. 실제 사용자 범위는 tuning_config.py의 BASE_PARAM_SPECS에서 지정합니다.
# low/high는 범위, step은 숫자형 간격, choices는 허용 선택값입니다.
# invested_ratio: 전체 계좌 평가액 중 투자할 비율(나머지는 현금).
# 리밸런싱 시점은 월요일 시작 달력 주마다 한 번으로 고정합니다.
# 따라서 trigger_mode/schedule_unit/schedule_interval은 튜닝 대상이 아닙니다.
# 나머지 trigger 값은 호환을 위해 보존되며 mode="time"에서는 실행 시점에 영향을 주지 않습니다.
BASE_PARAM_SPECS = {
	"invested_ratio": {"type": "float", "low": 0.80, "high": 1.00, "step": 0.05},  # 80~100% 투자
	"trigger_mode": {"type": "categorical", "choices": ["time"]},
	"schedule_unit": {"type": "categorical", "choices": ["week"]},
	"schedule_interval": {"type": "int", "low": 1, "high": 1, "step": 1},
	"drift_threshold_pct": {"type": "float", "low": 5.0, "high": 5.0, "step": 1.0},
	"both_policy": {"type": "categorical", "choices": ["any"]},
}
# Keep user-editable tuning values in personal_data/tuning_config.py; this module
# owns the search implementation and only imports those settings here.
_user_tuning_settings = load_tuning_settings()
for _setting_name in (
	"TUNING_METHOD", "N_TRIALS", "TUNE_TARGET_WEIGHTS", "SCORE_LABEL", "STUDY_NAME",
	"RANDOM_SEED", "SAVE_OPTUNA_DB", "ENABLE_PER_ACCOUNT_TUNING", "PER_ACCOUNT_TRIALS",
	"AUTO_OPEN_OPTUNA_REPORT_HTML", "AUTO_OPEN_TUNING_OVERVIEW_HTML",
	"AUTO_OPEN_BEST_BACKTEST_HTML", "FINAL_BACKTEST_METHOD", "FINAL_BACKTEST_VERBOSE",
	"TUNING_PERIOD", "VALIDATION_PERIOD", "TRAINING_START_TIME", "TRAINING_CUTOFF_TIME",
	"VALIDATION_END_TIME", "ENABLE_FIXED_VALIDATION", "ENABLE_WALK_FORWARD",
	"WALK_FORWARD_TRAINING_PERIOD", "WALK_FORWARD_TEST_PERIOD", "WALK_FORWARD_TRIALS",
	"AUTO_COLLECT_MISSING_DATA", "INSPECTED_DATA_RANGES", "WEIGHT_LOGIT_LOW",
	"WEIGHT_LOGIT_HIGH", "BASE_PARAM_SPECS",
):
	if hasattr(_user_tuning_settings, _setting_name):
		globals()[_setting_name] = getattr(_user_tuning_settings, _setting_name)

# 아래 ACTIVE_* 값은 계좌별 탐색 시 configure_account_tuning()이 자동 생성하므로 수정하지 마세요.
PARAM_SPECS = dict(BASE_PARAM_SPECS)
ACTIVE_TICKERS: tuple[str, ...] = ()
ACTIVE_BASE_WEIGHTS = {}
ACTIVE_PARAM_SPECS = dict(BASE_PARAM_SPECS)


def configure_account_tuning(target_weights):
	"""Prepare account-specific search dimensions for its target tickers."""
	global ACTIVE_TICKERS, ACTIVE_BASE_WEIGHTS, ACTIVE_PARAM_SPECS, PARAM_SPECS
	ACTIVE_TICKERS = tuple(str(ticker) for ticker in target_weights)
	if not ACTIVE_TICKERS:
		raise ValueError("종목 비중 튜닝을 위해 target_weights가 필요합니다.")
	ACTIVE_BASE_WEIGHTS = {str(ticker): float(weight) for ticker, weight in target_weights.items()}
	if (
		any(weight <= 0 for weight in ACTIVE_BASE_WEIGHTS.values())
		or abs(sum(ACTIVE_BASE_WEIGHTS.values()) - 1.0) > 1e-8
	):
		raise ValueError("튜닝 기준 target_weights는 모두 양수이고 합계가 1.0이어야 합니다.")

	# The last ticker is the reference dimension; only relative shifts are sampled.
	weight_specs = {
		f"weight_logit__{ticker}": {
			"type": "float",
			"low": WEIGHT_LOGIT_LOW,
			"high": WEIGHT_LOGIT_HIGH,
		}
		for ticker in ACTIVE_TICKERS[:-1]
		if TUNE_TARGET_WEIGHTS
	}
	ACTIVE_PARAM_SPECS = {**BASE_PARAM_SPECS, **weight_specs}
	PARAM_SPECS = dict(ACTIVE_PARAM_SPECS)
	return dict(ACTIVE_PARAM_SPECS)


def _target_weights_from_logits(params, tickers):
	if not tickers:
		raise ValueError("목표 비중을 계산할 종목 목록이 비어 있습니다.")
	if set(tickers) - set(ACTIVE_BASE_WEIGHTS):
		raise ValueError("로그잇 비중 계산에 필요한 기준 target_weights가 없습니다.")
	logits = [
		log(ACTIVE_BASE_WEIGHTS[ticker]) + float(params.get(f"weight_logit__{ticker}", 0.0))
		for ticker in tickers[:-1]
	]
	logits.append(log(ACTIVE_BASE_WEIGHTS[tickers[-1]]))
	if any(not isfinite(value) for value in logits):
		raise ValueError("종목 비중 로그잇은 유한한 숫자여야 합니다.")
	max_logit = max(logits)
	exponentials = [exp(value - max_logit) for value in logits]
	total = sum(exponentials)
	return {ticker: value / total for ticker, value in zip(tickers, exponentials)}


def decode_tuned_params(params, tickers=None):
	"""Replace internal weight logits with user-facing target_weights."""
	effective_tickers = tuple(str(ticker) for ticker in (tickers or ACTIVE_TICKERS))
	decoded = {
		key: value
		for key, value in params.items()
		if not key.startswith("weight_logit__") and key != "target_weights"
	}
	weights = params.get("target_weights")
	if weights is None:
		weights = _target_weights_from_logits(params, effective_tickers)
	else:
		weights = {str(ticker): float(weight) for ticker, weight in weights.items()}
		weight_sum = sum(weights.values())
		if any(weight < 0 for weight in weights.values()) or abs(weight_sum - 1.0) > 1e-8:
			raise ValueError("target_weights는 음수가 없어야 하고 합계가 1.0이어야 합니다.")
	decoded["target_weights"] = weights
	return decoded


def add_target_weight_columns(trials_df, tickers):
	"""Add each trial's normalized ticker weights for readable reports/exports."""
	if trials_df is None:
		return None
	frame = trials_df.copy()
	if not TUNE_TARGET_WEIGHTS:
		return frame
	tickers = tuple(str(ticker) for ticker in tickers)
	weight_columns = {ticker: f"target_weight__{ticker}" for ticker in tickers}
	for column in weight_columns.values():
		frame[column] = 0.0
	for row_index, row in frame.iterrows():
		params = {}
		for ticker in tickers[:-1]:
			column = next((name for name in (
				f"params_weight_logit__{ticker}", f"weight_logit__{ticker}"
			) if name in frame.columns), None)
			if column is not None and isfinite(float(row[column])):
				params[f"weight_logit__{ticker}"] = float(row[column])
		weights = _target_weights_from_logits(params, tickers)
		for ticker, weight in weights.items():
			frame.at[row_index, weight_columns[ticker]] = weight
	return frame


def get_report_param_specs(target_weight_groups):
	"""Return shared objective controls plus the union of human-readable ticker weights."""
	specs = dict(BASE_PARAM_SPECS)
	if not TUNE_TARGET_WEIGHTS:
		return specs
	for group in target_weight_groups:
		for ticker in group:
			specs[f"target_weight__{ticker}"] = {
				"type": "float",
				"low": 0.0,
				"high": 1.0,
				"summary_bin_width": 0.05,
			}
	return specs


def get_optuna_params(trial):
	params = base_config.get_optuna_params_for_specs(trial, ACTIVE_PARAM_SPECS)
	if TUNE_TARGET_WEIGHTS:
		weights = _target_weights_from_logits(params, ACTIVE_TICKERS)
		for ticker, weight in weights.items():
			trial.set_user_attr(f"target_weight__{ticker}", float(weight))
	return params


def get_random_search_space():
	return ACTIVE_PARAM_SPECS


def get_grid_search_space():
	return base_config.get_grid_search_space_for_specs(ACTIVE_PARAM_SPECS)


def check_constraints(params):
	return (
		0.0 <= float(params["invested_ratio"]) <= 1.0
		and int(params["schedule_interval"]) >= 1
		and float(params["drift_threshold_pct"]) >= 0.0
		and params["trigger_mode"] in {"time", "threshold", "both"}
		and params["schedule_unit"] in {"minute", "hour", "day", "week", "month"}
		and params["both_policy"] in {"any", "all"}
		and all(
			isfinite(float(value)) and WEIGHT_LOGIT_LOW <= float(value) <= WEIGHT_LOGIT_HIGH
			for key, value in params.items()
			if key.startswith("weight_logit__")
		)
	)


def calculate_objective(final_value, initial_value):
	"""Return ending account value as a percentage of its initial value."""
	initial_value = float(initial_value)
	return 0.0 if initial_value == 0 else float(final_value) / initial_value * 100.0


def calculate_objective_from_result(result):
	"""Score one account's ending marked-to-market value as % of initial capital."""
	account_values = [
		(float(info["final"]), float(info["initial"]))
		for info in result.get("per_account", {}).values()
		if info.get("final") is not None and info.get("initial") is not None
	]
	if len(account_values) != 1:
		raise ValueError("각 튜닝 스코프에는 정확히 하나의 계좌가 있어야 합니다.")
	final_value, initial_value = account_values[0]
	return 0.0 if initial_value == 0 else final_value / initial_value * 100.0


def execute_backtest(
	*,
	params,
	backtest_data,
	test_brokers,
	backtest_config,
	verbose=False,
	reset_brokers=True,
	initial_state=None,
	initial_values=None,
	initial_prices=None,
):
	"""Apply sampled knobs to one account and run the dedicated rebalance engine."""
	from copy import deepcopy

	from j3_infrastructure.back_test_method import run_portfolio_rebalancing_backtest

	accounts = deepcopy(backtest_config.accounts)
	if len(accounts) != 1:
		raise ValueError("fixed-ratio 계좌 튜닝은 계좌별 단일 스코프로 실행해야 합니다.")
	account = next(iter(accounts.values()))
	rebalance = account["rebalance"]
	rebalance["strategy"] = "fixed_ratio"
	rebalance["invested_ratio"] = float(params["invested_ratio"])
	rebalance["target_weights"] = decode_tuned_params(
		params, tickers=list(rebalance["target_weights"])
	)["target_weights"]
	trigger = rebalance.setdefault("trigger", {})
	trigger["mode"] = params["trigger_mode"]
	trigger["drift_threshold_pct"] = float(params["drift_threshold_pct"])
	trigger["both_policy"] = params["both_policy"]
	schedule = trigger.setdefault("schedule", {})
	schedule["unit"] = params["schedule_unit"]
	schedule["interval"] = int(params["schedule_interval"])

	result = run_portfolio_rebalancing_backtest(
		all_data=backtest_data,
		accounts=accounts,
		test_brokers=test_brokers,
		verbose=verbose,
		reset_brokers=reset_brokers,
		initial_state=initial_state,
		initial_values=initial_values,
		initial_prices=initial_prices,
	)
	result["tuned_params"] = decode_tuned_params(
		params, tickers=list(rebalance["target_weights"])
	)
	return result
