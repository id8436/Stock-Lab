"""Legacy MACD/gradient walk-forward tuning parameter settings."""
# 기본적으로 기간, 관심 티커 등은 백테스트에서 사용한 설정대로 진행한다.
from __future__ import annotations
import sys
from pathlib import Path

# 프로젝트 루트 경로 추가 (standalone 실행 시 import 안정화)
_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
	sys.path.insert(0, str(_project_root))

# ============================================================================
# 튜닝 실행 설정
# ============================================================================
# [사용자 설정] 선택 가능: 'optuna' | 'random' | 'grid'
TUNING_METHOD = 'optuna'
# [사용자 설정] 탐색 반복 횟수. 값이 클수록 오래 걸리지만 보통 결과가 좋아진다.
N_TRIALS = 1
# [사용자 설정] 실행 그룹 이름. 결과 파일명/Optuna 스터디명에 그대로 사용된다.
STUDY_NAME = 'macd_tuning'
# [사용자 설정] random/optuna 샘플링 재현용 시드.
RANDOM_SEED = 42
# [사용자 설정] True면 Optuna trial 이력을 sqlite(.db)로 저장해 이어서 튜닝할 수 있다.
#              False면 메모리에서만 실행되어 .db 파일이 생기지 않는다.
SAVE_OPTUNA_DB = False

# [사용자 설정] 계좌별 별도 튜닝 실행 여부
ENABLE_PER_ACCOUNT_TUNING = True
# [사용자 설정] None이면 N_TRIALS 사용. 계좌별 튜닝 시간을 줄이려면 정수 지정.
PER_ACCOUNT_TRIALS = None

# [사용자 설정] HTML 자동 열기 여부 (반복 실행이 많다면 False 권장)
AUTO_OPEN_OPTUNA_REPORT_HTML = True
AUTO_OPEN_BEST_BACKTEST_HTML = True

# ============================================================================
# 최종 백테스트 실행 방식 설정
# ============================================================================
# 선택 가능: 'sequential' (기본값) | 기타 확장 가능한 방식
# - 'sequential': 순차적 단일 회차 백테스트 (현재 지원)
# - 향후 추가 가능: 'monte_carlo', 'walk_forward', 'bootstrap' 등
#
# 참고:
# - 이 설정은 최고 파라미터를 찾은 후의 최종 백테스트에만 적용됨
# - 튜닝 중 각 시행(trial)의 백테스트는 TUNING_BACKTEST_METHOD 사용
#   (향후 필요 시 추가 가능, 현재는 'sequential' 고정)
FINAL_BACKTEST_METHOD = 'sequential'

# [사용자 설정] 최종 백테스트 로그 상세 출력 여부
# - True: 체결/상태 로그를 자세히 출력
# - False: 콘솔 출력을 줄여 실행 로그를 간결하게 유지
FINAL_BACKTEST_VERBOSE = False


# ============================================================================
# 탐색 파라미터 스펙
# ============================================================================
# 모든 항목은 legacy MACD/gradient 백테스트에 전달되는 파라미터이며,
# 전략 파라미터 + 백테스트 파라미터(익절/손절)를 함께 정의한다.
PARAM_SPECS = {
	# ===== 전략 1: MACD Oscillator =====
	'ema_short': {'type': 'int', 'low': 8, 'high': 16, 'step': 2},
	'ema_long': {'type': 'int', 'low': 20, 'high': 35, 'step': 3},
	'signal_period': {'type': 'int', 'low': 5, 'high': 13, 'step': 2},
	'lookback': {'type': 'int', 'low': 5, 'high': 15, 'step': 2},
	'attenuation': {'type': 'float', 'low': 1.0, 'high': 3.0, 'step': 0.5},

	# ===== 전략 2: Gradient Change =====
	'interval': {'type': 'int', 'low': 15, 'high': 30, 'step': 5},
	'recent_check_interval': {'type': 'int', 'low': 3, 'high': 9, 'step': 2},
	'weight': {'type': 'float', 'low': 0.005, 'high': 0.03, 'step': 0.005},
	'target_price_ratio': {'type': 'float', 'low': 0.01, 'high': 0.05, 'step': 0.01},

	# ===== 융합/포지션 사이징(안정성 위주로 기본값 고정 반영) =====
	'confidence_threshold': {'type': 'float', 'low': 0.2, 'high': 0.5, 'step': 0.1},
	'ps_min_ratio': {'type': 'float', 'low': 0.01, 'high': 0.03, 'step': 0.01},
	'ps_max_ratio': {'type': 'float', 'low': 0.08, 'high': 0.15, 'step': 0.01},
	'ps_confidence_threshold': {'type': 'float', 'low': 0.2, 'high': 0.5, 'step': 0.1},

	# ===== 백테스트 리스크 =====
	'stop_loss_percent': {'type': 'float', 'low': 1.0, 'high': 5.0, 'step': 0.5},
	'take_profit_percent': {'type': 'float', 'low': 3.0, 'high': 10.0, 'step': 0.5},
}


def _discrete_values(spec: dict):
	if spec['type'] == 'categorical':
		return list(spec['choices'])

	low = spec['low']
	high = spec['high']
	step = spec.get('step')
	if step is None:
		return [low, high]

	values = []
	current = low
	while current <= high + 1e-12:
		values.append(round(current, 10))
		current += step
	if spec['type'] == 'int':
		return [int(v) for v in values]
	return values


def get_optuna_params(trial):
	"""Optuna trial 객체로부터 PARAM_SPECS 기반 샘플링."""
	return get_optuna_params_for_specs(trial, PARAM_SPECS)


def get_optuna_params_for_specs(trial, param_specs: dict):
	"""공통 샘플러를 전략별 파라미터 스펙에 재사용한다."""
	sampled = {}
	for key, spec in param_specs.items():
		ptype = spec['type']
		if ptype == 'int':
			sampled[key] = trial.suggest_int(key, spec['low'], spec['high'], step=spec.get('step', 1))
		elif ptype == 'float':
			sampled[key] = trial.suggest_float(key, spec['low'], spec['high'], step=spec.get('step'))
		elif ptype == 'categorical':
			sampled[key] = trial.suggest_categorical(key, spec['choices'])
		else:
			raise ValueError(f'지원하지 않는 파라미터 타입: {ptype}')
	return sampled


def get_random_search_space():
	"""Random search용 스펙 반환."""
	return PARAM_SPECS


def get_grid_search_space():
	"""Grid search용 이산값 공간 반환."""
	return get_grid_search_space_for_specs(PARAM_SPECS)


def get_grid_search_space_for_specs(param_specs: dict):
	"""공통 grid 변환기를 전략별 파라미터 스펙에 재사용한다."""
	return {k: _discrete_values(spec) for k, spec in param_specs.items()}


def check_constraints(params):
	"""파라미터 제약 조건 검사."""
	if params['ema_long'] <= params['ema_short']:
		return False

	if params['recent_check_interval'] >= params['interval']:
		return False

	if params['take_profit_percent'] <= params['stop_loss_percent']:
		return False

	if params['ps_max_ratio'] < params['ps_min_ratio']:
		return False

	return True


def calculate_objective(final_krw, initial_krw):
	"""수익률(%) 기반 목적 함수."""
	return (final_krw - initial_krw) / initial_krw * 100

