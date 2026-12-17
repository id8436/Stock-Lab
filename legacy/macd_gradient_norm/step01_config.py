"""
step01: 백테스트 기본 설정

백테스트 기간, 자산, 종목 등 기본 설정을 관리합니다.
"""

import os
import sys
from pathlib import Path

# 프로젝트 루트 경로 추가 (j1, j2, j3 공용 import 안정화)
_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# ==================== 백테스트 기간 ====================
start_time = '2026-04-01 00:00:00'
end_time = '2026-04-05 23:59:59'

# ==================== 데이터 수집 단위 ====================
# yfinance 1m 제한 → 최근 7일, 5m/15m/30m → 60일, 60m → 730일.
# 요청 기간이 7일 이상 전이라면 '5m' 이상을 사용하세요.
collect_timeframe = '5m'

# ==================== 계좌별 설정 ====================
# 각 계좌는 독립된 예산 · 마켓 · 종목 · 브로커를 가짐 (실제 계좌 분리 시뮬레이션)
# 같은 마켓이라도 계좌를 나누면 브로커도 별도 인스턴스로 생성됩니다.
# 'broker'에는 브로커 클래스를 지정합니다. (인스턴스가 아니라 클래스)
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker
from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker
from j1_data_pipeline.phase01_trading_engine.KIS.overseas_client import KISOverseasBroker
from j3_infrastructure import (
    resolve_account_broker,
    build_test_brokers,
)

accounts = {
    '국내주식': {
        'market': 'KOSPI',
        'broker': KISBroker,
        'account_id': 'kis_domestic',
        'payment_currency': 'KRW',
        'budget': 5_000_000,  # 단위 쉼표처럼 읽히도록.
        'max_holdings': 20,
        'buy_watch_tickers': ['005930', '000660'],
        # sell_watch_tickers 생략 시 buy_watch_tickers와 동일하게 자동 처리됨.
    },
    '암호화폐': {
        'market': 'CRYPTO',
        'broker': BithumbBroker,
        'account_id': 'bithumb_spot',
        'payment_currency': 'KRW',
        'budget': 5_000_000,
        'max_holdings': 20,
        'buy_watch_tickers': ['BTC', 'ETH', 'DOGE', 'XRP'],
    },
    '해외주식:US': {
        'market': 'NASDAQ',
        'broker': KISOverseasBroker,   # 해외주식 전용 브로커 (overseas_client.py)
        'account_id': 'kis_overseas',
        'payment_currency': 'USD',
        'budget': 5_000,
        'max_holdings': 20,
        'buy_watch_tickers': ['AAPL', 'MSFT', 'GOOGL', 'AMZN'],
    },
}
strategy_name = 'strategy_macd'


# ==================== 브로커 설정 ====================
from j3_infrastructure import TestBroker

# 계좌별 실제 브로커 캐시 (계좌 이름 기준, 중복 생성 방지)
_broker_cache = {}

def broker_match(acc_name):
    """
    계좌별 브로커 반환 (데이터 수집용 — 실제 API 브로커)

    Args:
        acc_name: accounts dict의 키 (계좌 이름)
    Returns:
        Broker 인스턴스
    """
    return resolve_account_broker(accounts, acc_name, _broker_cache)


def get_test_brokers():
    """
    계좌별 독립 TestBroker 생성 (백테스트 실행용)

    각 계좌마다 독립 브로커 · 독립 예산의 TestBroker가 생성됩니다.
    실제 브로커의 거래 규칙(수수료 등)이 자동 복제됩니다.

    Returns:
        {계좌이름: TestBroker}
    """
    return build_test_brokers(accounts, broker_match, TestBroker)



# ==================== DB 설정 ====================
from j0_config import step02_fill_account_info

# DB 타입 선택: 'mysql' 또는 'sqlite'
DB_TYPE = 'sqlite'

# MySQL 설정
mysql_config = {
    'user': getattr(step02_fill_account_info, 'db_user'),
    'password': getattr(step02_fill_account_info, 'db_password'),
    'host': getattr(step02_fill_account_info, 'db_host'),
    'port': getattr(step02_fill_account_info, 'db_port'),
    'database': getattr(step02_fill_account_info, 'db_name'),
    'raise_on_warnings': getattr(step02_fill_account_info, 'db_raise_on_warnings'),
    'charset': getattr(step02_fill_account_info, 'db_charset'),
}

# SQLite 설정 - 현재 디렉토리 내 data 폴더에 저장
_current_dir = os.path.dirname(os.path.abspath(__file__))
_sqlite_dir = os.path.join(_current_dir, 'data')
os.makedirs(_sqlite_dir, exist_ok=True)

sqlite_config = {
    'database_path': os.path.join(_sqlite_dir, 'backtest_example.db'),
}

def get_db_config():
    """현재 DB_TYPE에 맞는 설정 반환"""
    if DB_TYPE == 'mysql':
        return {
            'type': 'mysql',
            'config': mysql_config
        }
    elif DB_TYPE == 'sqlite':
        return {
            'type': 'sqlite',
            'config': sqlite_config
        }
    else:
        raise ValueError(f"지원하지 않는 DB 타입: {DB_TYPE}")


#---- 로그 디렉토리 ----
log_dir = os.path.join(_current_dir, 'trading_logs')  # 기본적으로 이 config.py를 기준으로 디렉토리를 잡는다.


# ==================== Walk-Forward Optimization 설정 ====================
# Walk-Forward Optimization (WFO) 백테스트 활성화 여부
ENABLE_WALK_FORWARD = False

# WFO 설정 (ENABLE_WALK_FORWARD=True일 때만 사용)
WFO_CONFIG = {
    # 과거 몇 일을 학습(튜닝) 구간으로 할지
    'train_window_days': 7,
    
    # 학습 후 몇 일을 실제 거래 구간으로 할지
    'test_window_days': 1,
    
    # 창을 얼마나 이동할지 (일수)
    # 예: step_days=1 → 매일 새로운 튜닝 시작
    'step_days': 1,
    
    # 각 학습(train) 구간에서 몇 번 튜닝할지 (Optuna trials)
    # 값이 클수록 학습이 잘 되지만 시간이 오래 걸림
    'wfo_trials': 20,
}
