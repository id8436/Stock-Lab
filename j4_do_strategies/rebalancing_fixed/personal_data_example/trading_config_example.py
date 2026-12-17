"""이 파일을 personal_data/trading_config.py로 복사한 뒤 값을 확인하세요."""

# 기본은 paper 모드입니다. 모든 프로필과 제한을 검증한 뒤에만 live로 바꾸세요.
EXECUTION_MODE = "paper"
MAX_CYCLES = 5
ENABLE_STRATEGY_TRADING = False
ENABLE_REBALANCING = True
ENABLE_CRYPTO_PROFILE = False

# 런타임/위험 제한입니다. 금액은 해당 J0 계좌의 payment_currency 기준입니다.
INTERVAL = "1m"
CANDLES_COUNT = 2
PAYMENT_CURRENCY = "KRW"
MIN_ORDER_AMOUNT = 5_000
MAX_ORDER_AMOUNT = 1_000_000
MAX_HOLDINGS = 20
AUTO_LIMIT_SELL = False
CHECK_INTERVAL = 60
VERBOSE = True
LOG_TO_FILE = True
MAX_TRADES_PER_DAY = 100
MAX_DAILY_LOSS = 100_000
EMERGENCY_STOP_LOSS_RATE = 0.10
ENABLE_SHADOW_TEST_ENGINE = True
SHADOW_INIT_FROM_REAL_ASSETS = False
SHADOW_TEST_SLIPPAGE_RATE = 0.0

# j0_account_name은 J0 step02 accounts의 계좌명, strategy_account는
# 종목/비중을 가져올 test_config.py ACCOUNTS의 계좌명입니다.
# 실제 계좌번호와 API 키/시크릿은 J0에 두고, 이 파일에는 복사하지 마세요.
# shadow_budget은 실계좌 잔액이 아니라 Shadow TestBroker의 가상 시작 예산입니다.
TRADING_ACCOUNTS = {
    "국내주식_거래": {
        "enabled": True,
        "j0_account_name": "REPLACE_WITH_J0_ACCOUNT_NAME",  # J0 계좌 key 입력 (예: kis_ISA)
        "strategy_account": "국내주식_계좌",  # test_config.py ACCOUNTS의 계좌명
        "shadow_budget": 3_000_000,
        "max_order_amount": 1_000_000,
    },
    "미국주식_거래": {
        "enabled": True,
        "j0_account_name": "REPLACE_WITH_J0_ACCOUNT_NAME",
        "strategy_account": "미국주식_계좌",
        "shadow_budget": 5_000,
        "max_order_amount": 1_000,
    },
    "암호화폐_거래": {
        "enabled": True,
        "j0_account_name": "REPLACE_WITH_J0_ACCOUNT_NAME",
        "strategy_account": "암호화폐_계좌",
        "shadow_budget": 4_000_000,
        "max_order_amount": 1_000_000,
        # 거래에서만 비중을 바꿀 때 지정합니다. 생략한 값은 test_config 설정을 사용합니다.
        "rebalance_overrides": {
            "target_weights": {
                "BTC": 0.40,
                "ETH": 0.30,
                "XRP": 0.15,
                "ADA": 0.10,
                "SOL": 0.05,
            }
        },
    },
}

