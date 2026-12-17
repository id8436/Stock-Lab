"""Analyze this strategy's backtest results with shared J3 infrastructure."""
import step04_analysis_config as config
from j3_infrastructure.analysis_tools.step02_analyze import main as _analyze


def main() -> None:
    if not config.MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"백테스트 manifest가 없습니다: {config.MANIFEST_PATH}. "
            "먼저 이 폴더의 "
            "step02_collect_data.py와 step03_run_backtest.py를 실행하세요."
        )
    _analyze(
        manifest_path=config.MANIFEST_PATH,
        output_dir=config.OUTPUT_DIR,
        config_module=config,
    )


if __name__ == "__main__":
    main()

