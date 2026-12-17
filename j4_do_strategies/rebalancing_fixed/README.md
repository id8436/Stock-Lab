# 고정 비율 리밸런싱 실행

Hermes 컴퓨터의 기존 체크아웃에서 `git pull --ff-only`로 반영한 뒤 저장소 루트에서 실행합니다. 첫 설치 시 가상환경의 Python으로 `python -m pip install -r requirements.txt`를 실행합니다. 사용할 계좌와 종목·목표 비중 설정은 [개인 설정 예제](personal_data_example/README.md)를 참고하세요.

## 백테스트와 튜닝

```text
python j4_do_strategies/rebalancing_fixed/step02_collect_data.py
python j4_do_strategies/rebalancing_fixed/step03_run_backtest.py
python j4_do_strategies/rebalancing_fixed/step05_analyze.py
python j4_do_strategies/rebalancing_fixed/step06_draw_chart.py
python j4_do_strategies/rebalancing_fixed/step08_run_tuning.py --offline
```

데이터 수집 단계는 브로커 데이터 API를 사용합니다. 이미 수집된 SQLite 데이터로 백테스트하거나 `--offline` 튜닝을 할 때는 수집 단계를 생략할 수 있습니다. SQLite DB는 `personal_data/data/`, 결과는 `personal_data/` 아래 `backtest_results/`, `analysis_results/`, `tuning_results/`에 생성됩니다. 다른 컴퓨터에서 만든 백테스트 결과의 manifest에는 원래 절대 경로가 들어 있으므로, 결과를 옮겼다면 새 위치에서 백테스트를 다시 실행해 manifest를 갱신합니다.

## Hermes에서 거래 1회 실행

```text
python j4_do_strategies/rebalancing_fixed/step11_preview_run.py
python "j4_do_strategies/rebalancing_fixed/step12_run_trading(once).py"
```

미리보기는 시세와 설정 모드에 해당하는 잔고를 바탕으로 주문 계획을 표시합니다. 예제 설정의 기본 모드는 `paper`입니다. Hermes 스케줄에는 1회 실행 명령을 사용합니다. 정상 완료와 주문 없음은 종료 코드 `0`이며, 실행 실패나 일부 주문 실패는 `1`입니다. 상세 결과는 `personal_data/trading_logs/`에 기록됩니다.

`personal_data/state/paper.json`과 `live.json`은 각 모드에서 처음 상태를 기록할 때 생성됩니다. 시장·계좌별 마지막 리밸런싱 시각, 일일 거래 기록·손실, 원가와 모의 잔고를 보관합니다. 일일 한도와 주간 리밸런싱 기준은 실행 컴퓨터의 현지 시간으로 계산합니다. 예전 `trading_logs/rebalance_state.json`은 계좌와 모드를 식별할 수 없어 자동 승계하지 않습니다. 기존 실거래를 전환할 때는 마지막 리밸런싱 시점을 확인하고 첫 실행 일정을 정하세요.

실거래 결과는 브로커 주문 접수 응답을 기준으로 기록합니다. 실주문 요청 도중 실패하면 `live.json`의 `pending_orders`에 확인이 필요한 주문이 남고 이후 실거래 실행은 중단됩니다. 거래 로그와 브로커 주문·체결 내역을 대조해 주문 상태와 계좌 잔고를 확인한 다음, 스케줄을 멈춘 상태에서 해당 목록을 비우고 스케줄을 재개합니다. 주문 상태 파일과 잠금 파일은 해당 컴퓨터의 `personal_data/`에 보관합니다.
