"""
데이터 수집 스크립트
step01_config의 accounts 설정으로 분봉 데이터를 DB에 수집
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import step01_config
from j3_do_strategies.infrastructure import collect_from_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect minute data for MACD + Gradient backtest config.")
    parser.add_argument("--dry-run", action="store_true", help="Print ticker/period plan without DB writes.")
    args = parser.parse_args()

    collect_from_config(step01_config, dry_run=bool(args.dry_run))


if __name__ == "__main__":
    main()
