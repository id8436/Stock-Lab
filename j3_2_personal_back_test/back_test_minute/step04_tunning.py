import time
# Optuna 튜닝 함수 정의
def objective(trial):
    """
    Optuna가 최적화할 목적 함수

    Args:
        trial: optuna.trial.Trial 객체

    Returns:
        float: 최종 자산 (KRW 기준)
    """
    # 파라미터 생성
    params = get_optuna_params(trial)

    # 제약 조건 검사
    if not check_constraints(params):
        return float('-inf')

    # 재시도 로직
    for retry in range(TUNING_CONFIG['retry_count']):
        try:
            # BacktestEngine으로 백테스팅 실행
            engine = BacktestEngine(params=params,
                 data_preprocesser=back_testing_config.data_preprocesser, strategy_logic=back_testing_config.strategy_logic,
                 initial_krw=back_testing_config.initial_krw,
                 start_time=back_testing_config.start_time, end_time=back_testing_config.end_time)
            engine.run_backtest()

            # 평가 지표: 'krw' 자산 기준 최종 자산
            return int(engine.assets.get('krw', 0))

        except Exception as e:
            print(f"Error during trial {trial.number}, retrying... ({retry + 1}/{TUNING_CONFIG['retry_count']}) Error: {e}")
            time.sleep(TUNING_CONFIG['retry_delay'])

    return float('-inf')  # 재시도 실패 시 매우 낮은 점수 리턴


def safe_save(content, base_name, mode="w", is_binary=False):
    """저장하는데, 파일이 열려있는 등 기존 덮어쓰기가 안될 때 새 파일 적절히 저장용."""
    import os

    # 디렉토리가 없으면 생성
    dir_path = os.path.dirname(base_name)
    if dir_path and not os.path.exists(dir_path):
        os.makedirs(dir_path, exist_ok=True)
        print(f"📁 Created directory: {dir_path}")

    name, ext = os.path.splitext(base_name)
    for i in range(100):
        suffix = f"_{i}" if i > 0 else ""
        file_name = f"{name}{suffix}{ext}"
        try:
            with open(file_name, mode + ("b" if is_binary else ""), encoding=None if is_binary else "utf-8") as f:
                f.write(content)
            print(f"✅ Saved as: {file_name}")
            return file_name
        except Exception as e:
            print(f"❌ Failed to save {file_name}: {e}")
            continue
    raise RuntimeError(f"❌ Failed to save {base_name} after 100 attempts.")


############## 튜닝과정.
import optuna
from j3_0_back_test.step03_back_tasting.backtest_from_db import BacktestEngine
from j3_2_personal_back_test.back_test_minute import step01_config as back_testing_config
from j3_2_personal_back_test.back_test_minute.step01_config import (
    get_optuna_params, check_constraints,  # 튜닝에 사용하는 함수.
    OPTUNA_STUDY_CONFIG, TUNING_CONFIG,  # 튜닝 매개변수.
    RESULT_CSV_PATH, RESULT_HTML_PATH  # 저장경로 가져오기.
)

# print 없애서 병목 제거.
# import builtins
# builtins.print = lambda *args, **kwargs: None

# 최적화 (최대화)
study = optuna.create_study(**OPTUNA_STUDY_CONFIG)

# 튜닝 실행
study.optimize(
    objective,
    n_trials=TUNING_CONFIG['n_trials'],
    show_progress_bar=TUNING_CONFIG['show_progress_bar']
)

# 결과 출력
print("Best parameters:", study.best_params)
print("Best final asset value:", study.best_value)

# CSV. 모든 결과 저장
df = study.trials_dataframe()
df.dropna(how='all', inplace=True)
safe_save(df.to_csv(index=False, path_or_buf=None, lineterminator='\n'), RESULT_CSV_PATH)

# 시각화
import optuna.visualization as vis
import sklearn  # noqa  # sklearn이 있어야 시각화가 제대로 된다. 이건 설치되지 않은 패키지가 있다면 에러 발생시키기용도.
import plotly.io as pio

# 시각화 목록
figures = {
    "Optimization History": vis.plot_optimization_history(study),
    "Parameter Importances": vis.plot_param_importances(study),
    "Contour": vis.plot_contour(study),
    "Slice": vis.plot_slice(study),
    "Parallel Coordinates": vis.plot_parallel_coordinate(study),
    "EDF": vis.plot_edf(study),
}

# HTML 문자열 생성
html_parts = ["<html><head><title>Optuna Visualizations</title></head><body>"]
for title, fig in figures.items():
    html_parts.append(f"<h2>{title}</h2>")
    html_parts.append(pio.to_html(fig, include_plotlyjs='cdn', full_html=False))
html_parts.append("</body></html>")

# HTML 저장
html_str = "\n".join(html_parts)
safe_save(html_str, RESULT_HTML_PATH)