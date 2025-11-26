import argparse
from typing import Dict, Optional

from j3_0_back_test.back_testing_jinhan import Test as BacktestTest


def run_backtest(params: Dict, start: Optional[str], end: Optional[str]):
    test = BacktestTest(params=params, start=start or '2025-08-01 00:00:00', end=end or '2025-08-31 23:59:59')
    test.test_determine_and_sell()


def main():
    parser = argparse.ArgumentParser(description='Step4: 백테스트 실행 (DB 기반)')
    parser.add_argument('--param1', type=int, required=True)
    parser.add_argument('--param2', type=int, required=True)
    parser.add_argument('--param3', type=float, required=True)
    parser.add_argument('--param4', type=float, required=True)
    parser.add_argument('--start', type=str, default=None, help='예: 2025-08-01 00:00:00')
    parser.add_argument('--end', type=str, default=None, help='예: 2025-08-31 23:59:59')
    args = parser.parse_args()

    params = {
        'param1': args.param1,
        'param2': args.param2,
        'param3': args.param3,
        'param4': args.param4,
    }
    run_backtest(params, args.start, args.end)


if __name__ == '__main__':
    main()
