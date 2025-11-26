from j0_personal_setting import secret

# DB관련.
db_info = {
    'user': secret.db_user,
    'password': secret.db_password,
    'host': secret.db_host,
    'port': secret.db_port,
    'database': secret.db_name,
    'raise_on_warnings': secret.db_raise_on_warnings,
    'charset': secret.db_charset,
}
# 기간 및 자산 설정.
start_time = '2025-11-01 00:00:00'
end_time = '2025-11-06 23:59:59'
initial_krw = 1000000
# 관심 티커.
interest_tickers = {
    'CRYPTO': [
        'BTC',
        'ETH',
        'USDT',
        'XRP',
        'SOL',
    ]
}
# 전략 선택.
from j1_data_pipeline.step02_preprocessing.from_data import normalize_final_to_one as data_preprocesser
from j2_strategy.gradient_change import lowerThanMean_PlusGradient as strategy_logic
data_preprocesser = data_preprocesser
strategy_logic = strategy_logic

# 테스트 파라미터
test_params = {
    'param1': 1400,  # batch
    'param2': 40,  # recent_check_interval
    'param3': 0.007,  # weight
    'param4': 0.079,  # target_price
}

# 거래머신 설정 - 시장별 브로커
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.client import BithumbBroker
from j1_data_pipeline.step00_trading_engine.KIS.client import KISBroker

def broker_match(market):
    '''마켓에 따라 브로커 지정.'''
    if market == 'CRYPTO':
        broker = BithumbBroker()
    elif market == 'KOSPI' or market == 'KOSDAQ':
        broker = KISBroker()
    else:
        broker = None  # 해외주식은 아직 구현 못함;
    return broker

"""
튜닝 파라미터 설정 파일

Optuna가 탐색할 파라미터 범위를 정의합니다.
"""

# Optuna 튜닝 파라미터 범위 설정
def get_optuna_params(trial):
    """파라미터 범위 지정."""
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
    'n_trials': 5,  # 시도 횟수
    'show_progress_bar': True,  # 진행상황 표시
    'retry_count': 10,  # DB 연결 끊김 등의 경우 재시도 횟수
    'retry_delay': 5,  # 재시도 대기 시간 (초)
}

# 결과 저장 경로 설정
import os
from datetime import datetime
_current_dir = os.path.dirname(__file__)
_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
RESULT_CSV_PATH = os.path.join(_current_dir, "results", f"optuna_tuning_results_{_timestamp}.csv")
RESULT_HTML_PATH = os.path.join(_current_dir, "results", f"optuna_visualizations_{_timestamp}.html")


