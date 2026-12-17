"""리밸런싱 백테스트 대상 OHLCV 데이터 수집."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import step01_config
from j4_do_strategies.rebalancing_fixed.config_runtime import DATABASE_PATH
from j3_infrastructure import collect_from_config

# 현재 이 예제는 SQLite만 지원합니다. 다른 저장소를 사용하려면 DB 어댑터도 함께 구현해야 합니다.
DB_TYPE = "sqlite"
# 기본 DB 파일 위치. 다른 파일을 쓰려면 경로를 바꾸세요(상위 data 폴더는 자동 생성).
SQLITE_DB_PATH = DATABASE_PATH


def get_db_config() -> dict:
    """수집 데이터 저장소 설정. 기본은 파일 기반 SQLite입니다."""
    if DB_TYPE != "sqlite":
        raise ValueError(f"지원하지 않는 데이터베이스: {DB_TYPE}")
    SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return {"type": "sqlite", "config": {"database_path": str(SQLITE_DB_PATH)}}


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect fixed-ratio rebalancing data.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="수집할 시장/종목/기간만 출력합니다. 외부 API 호출이나 DB 쓰기는 하지 않습니다.",
    )
    args = parser.parse_args()
    collect_from_config(
        step01_config,
        dry_run=args.dry_run,
        db_config_getter=get_db_config,
    )


if __name__ == "__main__":
    main()


