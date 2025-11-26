"""
튜닝 파라미터 설정 파일

Optuna가 탐색할 파라미터 범위를 정의합니다.
"""

# Optuna 튜닝 파라미터 범위 설정
def get_optuna_params(trial):
    """
    Optuna trial 객체를 받아서 탐색할 파라미터를 반환

    Args:
        trial: optuna.trial.Trial 객체

    Returns:
        dict: 파라미터 딕셔너리
    """
    params = {
        'param1': trial.suggest_int('param1', 1200, 1600, step=10),
        'param2': trial.suggest_int('param2', 30, 70, step=1),
        'param3': trial.suggest_float('param3', 0.001, 0.01, step=0.0003),
        'param4': trial.suggest_float('param4', 0.05, 0.15, step=0.01),
    }
    return params


# 파라미터 제약 조건 검사
def check_constraints(params):
    """
    파라미터 제약 조건을 검사

    Args:
        params: 파라미터 딕셔너리

    Returns:
        bool: 제약 조건을 만족하면 True, 아니면 False
    """
    # param2가 param1보다 작아야 함
    if params['param2'] > params['param1']:
        return False

    return True


# Optuna 최적화 설정
OPTUNA_STUDY_CONFIG = {
    'direction': 'maximize',  # 최대화 문제
    'load_if_exists': True,   # 중복된 시도 방지
}

# 튜닝 실행 설정
TUNING_CONFIG = {
    'n_trials': 500,  # 시도 횟수
    'show_progress_bar': True,  # 진행상황 표시
    'retry_count': 10,  # DB 연결 끊김 등의 경우 재시도 횟수
    'retry_delay': 5,  # 재시도 대기 시간 (초)
}

# 결과 저장 경로 (j3_1_back_test_personal_setting 폴더 내)
import os
_current_dir = os.path.dirname(__file__)
RESULT_CSV_PATH = os.path.join(_current_dir, "results", "optuna_tuning_results.csv")
RESULT_HTML_PATH = os.path.join(_current_dir, "results", "optuna_visualizations.html")

