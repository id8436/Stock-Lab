# j5_personal_trading/test_strategy

개인 전략을 단계별(스텝별)로 선택·조합하여 실행할 수 있는 스크립트 모음입니다. j1~j4의 공용 모듈을 그대로 활용하고, 필요한 단계만 골라 쓸 수 있도록 구성했습니다.

구성
- step1_data.py: 데이터 수집 (j1 InfoMachine 사용). 티커/인터벌 선택, CSV 저장
- step2_filter.py: 전처리/필터 선택 적용 (기본: normalize_final_to_one). 복원 정보(restore_info) JSON 저장
- step3_signal.py: 전략 선택 및 시그널 산출 (기본: j2 gradient_change.lowerThanMean_PlusGradient)
- step4_backtest.py: j3 백테스트 래퍼 (back_testing_jinhan.Test 실행)
- step5_execute.py: 시그널을 이용해 실제 주문 실행 또는 드라이런 (j4의 Bithumb Machine 사용)
- run_pipeline.py: 위 단계를 파이프라인으로 순차 실행하도록 오케스트레이션

출력 경로
- outputs/data: step1에서 저장되는 원천 데이터(csv)
- outputs/processed: step2의 전처리 결과(csv) 및 restore_info.json
- outputs/signals: step3의 시그널 결과(csv)

빠른 예시
1) 데이터 수집
   python step1_data.py --tickers BTC,ETH --interval 1m --asset-type crypto --payment-currency KRW

2) 전처리
   python step2_filter.py --method normalize_final_to_one

3) 시그널 산출(파라미터 예시)
   python step3_signal.py --param1 40 --param2 40 --param3 0.0025 --param4 0.02

4) 드라이런 실행(주문하지 않음)
   python step5_execute.py --dry-run --signals-file outputs\signals\signals.csv

5) 전체 파이프라인(데이터→전처리→시그널까지)
   python run_pipeline.py --steps 1,2,3 --tickers BTC,ETH --interval 1m --param1 40 --param2 40 --param3 0.0025 --param4 0.02

주의
- 실제 주문 실행 시 step5_execute.py에서 --dry-run 플래그를 제거하면 실거래가 발생합니다. 신중히 사용하세요.
- j1~j4의 기존 코드는 변경하지 않습니다. 이 디렉토리의 스크립트는 해당 모듈을 래핑하여 사용합니다.

본 파이프라인에서 굳이 필요 없어 보이는 j1~j4 일부 단계(수정하지 않음, 참고용)
- j1 step00의 KIS/creon 관련 엔진: 현재 개인 전략이 암호화폐(빗썸) 중심일 경우 필요 없음.
- j1 step04의 시가총액 기반 필터(KRX/NYSE/SP500 등): 암호화폐 중심 전략에서는 사용하지 않아도 됩니다.
- j4_trading/crypto_process.py의 무한 루프 실행 스크립트: 본인의 j5 파이프라인(step5_execute.py)로 대체 가능하지만, 기존 스크립트는 그대로 두었습니다.
- j3의 optuna 튜닝/시각화 파일: 본 파이프라인에서 필수는 아님(원하면 사용).
