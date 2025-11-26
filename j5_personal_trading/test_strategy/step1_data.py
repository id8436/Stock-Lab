import argparse
import os
import pandas as pd
from typing import List

from j1_data_pipeline.step01_get_origin_data.base_data_machine import InfoMachine


def parse_tickers(tickers_str: str) -> List[str]:
    return [t.strip() for t in tickers_str.split(',') if t.strip()]


def fetch_and_save(tickers: List[str], interval: str, asset_type: str, payment_currency: str, output_dir: str):
    os.makedirs(output_dir, exist_ok=True)
    info_machine = InfoMachine(asset_type=asset_type)
    saved_files = []
    for ticker in tickers:
        try:
            df = info_machine.get_price_df(interval=interval, code=ticker, payment_currency=payment_currency)
            if df is None or df.empty:
                print(f"[WARN] 데이터 없음: {ticker}")
                continue
            file_path = os.path.join(output_dir, f"{asset_type}_{ticker}_{interval}.csv")
            df.to_csv(file_path, encoding='utf-8')
            print(f"[OK] 저장: {file_path} (rows={len(df)})")
            saved_files.append(file_path)
        except Exception as e:
            print(f"[ERROR] {ticker}: {e}")
    return saved_files


def main():
    parser = argparse.ArgumentParser(description="Step1: 데이터 수집")
    parser.add_argument('--tickers', type=str, default='BTC', help='콤마로 구분: 예) BTC,ETH')
    parser.add_argument('--interval', type=str, default='1m', help='crypto 예: 1m,3m,5m,10m,15m,30m,1h,4h,6h,12h,24h,1w')
    parser.add_argument('--asset-type', type=str, default='crypto', choices=['crypto', 'stock'])
    parser.add_argument('--payment-currency', type=str, default='KRW')
    parser.add_argument('--output-dir', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'data'))
    args = parser.parse_args()

    tickers = parse_tickers(args.tickers)
    fetch_and_save(tickers, args.interval, args.asset_type, args.payment_currency, args.output_dir)


if __name__ == '__main__':
    main()
