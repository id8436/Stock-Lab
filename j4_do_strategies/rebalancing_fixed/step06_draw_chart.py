"""portfolio_rebalancing_fixed 가격·거래 자료의 차트를 생성합니다.

공용 시각화 함수로 백테스트 manifest의 가격 CSV를 하나씩 처리합니다.
"""
import json
import sys
from pathlib import Path

_ANALYSIS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
for _path in (_ANALYSIS_DIR, _PROJECT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import step04_analysis_config as config
from step04_analysis_config import MANIFEST_PATH, OUTPUT_DIR
from j3_infrastructure.analysis_tools.step03_draw_chart import create_candlestick_chart
import pandas as pd


def main() -> None:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"백테스트 manifest가 없습니다: {MANIFEST_PATH}. "
            "먼저 이 폴더의 "
            "step03_run_backtest.py를 실행하세요."
        )

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    run_dir = Path(manifest["latest_run_dir"])
    prices_dir = run_dir / "prices"
    trades_path = Path(manifest["trades_csv"]) if manifest.get("trades_csv") else None
    trades = pd.read_csv(trades_path) if trades_path and trades_path.exists() else pd.DataFrame()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    price_files = sorted(prices_dir.glob("*.csv"))
    if not price_files:
        raise FileNotFoundError(f"가격 CSV를 찾을 수 없습니다: {prices_dir}")

    for price_path in price_files:
        price_df = pd.read_csv(price_path)
        ticker_trades = trades
        if not trades.empty:
            ticker = price_path.stem.rsplit("_", 1)[-1]
            if "ticker" in trades.columns:
                ticker_trades = trades[trades["ticker"].astype(str) == ticker].copy()
            ticker_trades = ticker_trades.rename(
                columns={"time": "Time", "action": "Type", "price": "Price"}
            )

        fig = create_candlestick_chart(
            price_df,
            ticker_trades if not ticker_trades.empty else None,
            config_module=config,
        )
        output_path = OUTPUT_DIR / f"{price_path.stem}.html"
        fig.write_html(str(output_path))
        print(f"차트 저장: {output_path}")


if __name__ == "__main__":
    main()

