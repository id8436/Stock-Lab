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
start_time = '2025-10-01 00:00:00'
end_time = '2025-10-30 23:59:59'
initial_krw = 1000000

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
