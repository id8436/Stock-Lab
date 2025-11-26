import argparse
import os
import sys

# Ensure this directory is importable regardless of current working dir
CURRENT_DIR = os.path.dirname(__file__)
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

import step1_data
import step2_filter
import step3_signal
import step4_backtest
import step5_execute


def main():
    parser = argparse.ArgumentParser(description='j5 개인전략 파이프라인 실행기 (선택 스텝 실행)')
    parser.add_argument('--steps', type=str, required=True, help='쉼표구분 단계: 예) 1,2,3 또는 1,3,5')

    # 공통 디렉토리
    default_out = os.path.join(CURRENT_DIR, 'outputs')
    data_dir = os.path.join(default_out, 'data')
    processed_dir = os.path.join(default_out, 'processed')
    signals_dir = os.path.join(default_out, 'signals')

    # step1 options
    parser.add_argument('--tickers', type=str, default='BTC', help='예: BTC,ETH')
    parser.add_argument('--interval', type=str, default='1m')
    parser.add_argument('--asset-type', type=str, default='crypto', choices=['crypto', 'stock'])
    parser.add_argument('--payment-currency', type=str, default='KRW')
    parser.add_argument('--data-dir', type=str, default=data_dir)

    # step2 options
    parser.add_argument('--processed-dir', type=str, default=processed_dir)
    parser.add_argument('--method', type=str, default='normalize_final_to_one', choices=['normalize_final_to_one'])

    # step3 options
    parser.add_argument('--signals-dir', type=str, default=signals_dir)
    parser.add_argument('--param1', type=int, default=40)
    parser.add_argument('--param2', type=int, default=40)
    parser.add_argument('--param3', type=float, default=0.0025)
    parser.add_argument('--param4', type=float, default=0.02)

    # step4 options
    parser.add_argument('--start', type=str, default=None)
    parser.add_argument('--end', type=str, default=None)

    # step5 options
    parser.add_argument('--dry-run', action='store_true')

    args = parser.parse_args()

    steps = [s.strip() for s in args.steps.split(',') if s.strip()]

    for s in steps:
        if s == '1':
            tickers = step1_data.parse_tickers(args.tickers)
            step1_data.fetch_and_save(tickers, args.interval, args.asset_type, args.payment_currency, args.data_dir)
        elif s == '2':
            step2_filter.process_files(args.data_dir, args.processed_dir, args.method)
        elif s == '3':
            step3_signal.generate_signals(args.processed_dir, args.signals_dir, args.param1, args.param2, args.param3, args.param4)
        elif s == '4':
            params = {'param1': args.param1, 'param2': args.param2, 'param3': args.param3, 'param4': args.param4}
            step4_backtest.run_backtest(params, args.start, args.end)
        elif s == '5':
            signals_file = os.path.join(args.signals_dir, 'signals.csv')
            step5_execute.execute_from_signals(signals_file, dry_run=args.dry_run, payment_currency=args.payment_currency)
        else:
            print(f"[WARN] 알 수 없는 스텝: {s}")


if __name__ == '__main__':
    main()
