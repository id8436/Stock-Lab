

# 로그 파일 설정 (콘솔 출력을 파일로 저장)
from datetime import datetime
import sys
import os

# 로그 파일 경로: j3_1_back_test_personal_setting 폴더
log_dir = os.path.join(os.path.dirname(__file__), 'logs')
os.makedirs(log_dir, exist_ok=True)  # 폴더가 없으면 생성

log_filename = os.path.join(log_dir, f'backtest_log_{datetime.now().strftime("%Y%m%d_%H%M%S")}.txt')
log_file = open(log_filename, 'w', encoding='utf-8')


# stdout을 파일과 콘솔 모두에 출력하는 클래스
class Tee:
    def __init__(self, *files):
        self.files = files

    def write(self, data):
        for f in self.files:
            f.write(data)
            f.flush()

    def flush(self):
        for f in self.files:
            f.flush()


# 원본 stdout 백업
original_stdout = sys.stdout
# stdout을 파일과 콘솔 모두에 출력
sys.stdout = Tee(original_stdout, log_file)

print(f"📝 로그 파일: {log_filename}")
print("=" * 80)


from j3_0_back_test.step03_back_tasting.backtest_from_db import BacktestEngine
from j3_2_personal_back_test.back_test_minute import step01_config as back_testing_config
try:
    # 백테스팅 실행
    engine = BacktestEngine(params=back_testing_config.test_params,
                 data_preprocesser=back_testing_config.data_preprocesser, strategy_logic=back_testing_config.strategy_logic,
                 initial_krw=back_testing_config.initial_krw,
                 start_time=back_testing_config.start_time, end_time=back_testing_config.end_time)
    engine.run_backtest()

    # 최종 수익률 확인
    print(f"최종 KRW: {engine.assets.get('krw', 0):,.0f}")
finally:
    # 로그 파일 닫기
    sys.stdout = original_stdout
    log_file.close()
    print(f"\n✅ 로그가 저장되었습니다: {log_filename}")