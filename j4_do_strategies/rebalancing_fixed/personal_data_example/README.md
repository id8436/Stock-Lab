# 개인 설정 시작하기

이 디렉터리의 예제 파일은 Git에 포함됩니다. 실제 사용자 값은 이곳이 아니라 `personal_data/`에 복사해 입력하세요.

1. `test_config_example.py`를 `personal_data/test_config.py`로 복사한 뒤, J0에서 등록한 `account_id`, 데이터 기간, 백테스트 예산과 `target_weights`를 설정합니다.
2. `tuning_config_example.py`를 `personal_data/tuning_config.py`로 복사한 뒤, 탐색 횟수와 검증/WFO 기간을 설정합니다. 기준 종목·비중은 `test_config.py`에서만 관리합니다.
3. `trading_config_example.py`를 `personal_data/trading_config.py`로 복사한 뒤, 거래 안전 한도와 거래할 계좌를 설정합니다. 기본 실행 모드는 `paper`입니다. 실제 주문 전에는 이 설정과 계좌를 반드시 확인하세요.

`TRADING_ACCOUNTS`의 key는 `test_config.py`의 `ACCOUNTS` key와 같아야 합니다. 일반적으로 종목 비중은 `test_config.py` 값을 공유하며, 거래에서만 다른 비중을 원할 때만 `rebalance_overrides`를 명시합니다.

`personal_data/`는 사용자별 데이터/비밀 설정 폴더이므로 Git에 커밋하지 마세요. API 자격증명은 이 예제나 전략 설정에 적지 말고, 기존 J0 계좌 설정 기능을 사용하세요. 예제의 `REPLACE_WITH_J0_ACCOUNT_ID`를 실제 계좌 ID로 바꾸기 전에는 거래 프로필을 사용할 수 없습니다.


