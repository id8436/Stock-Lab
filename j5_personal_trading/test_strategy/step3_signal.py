import argparse
import os
import glob
import json
from datetime import datetime
from typing import Dict, List

import pandas as pd

from j2_strategy.gradient_change import lowerThanMean_PlusGradient as Logic_machine


def parse_key(filename_no_ext: str):
    # expected: {asset_type}_{ticker}_{interval}
    parts = filename_no_ext.split('_')
    if len(parts) < 3:
        return None, None, None
    asset_type = parts[0]
    interval = parts[-1]
    ticker = '_'.join(parts[1:-1])
    return asset_type, ticker, interval


def generate_signals(processed_dir: str, output_dir: str, param1: int, param2: int, param3: float, param4: float,
                      restore_info_file: str = None) -> str:
    os.makedirs(output_dir, exist_ok=True)
    if restore_info_file is None:
        restore_info_file = os.path.join(processed_dir, 'restore_info.json')

    if not os.path.exists(restore_info_file):
        raise FileNotFoundError(f"restore_info.json이 필요합니다: {restore_info_file}")

    with open(restore_info_file, 'r', encoding='utf-8') as f:
        restore_map: Dict[str, float] = json.load(f)

    csv_files = glob.glob(os.path.join(processed_dir, '*.csv'))
    rows: List[dict] = []

    params = {
        'param1': param1,
        'param2': param2,
        'param3': param3,
        'param4': param4,
    }

    for file_path in csv_files:
        base = os.path.basename(file_path)
        key = os.path.splitext(base)[0]
        if key not in restore_map:
            # skip files that are not part of processed set (e.g., temporary)
            continue
        try:
            df = pd.read_csv(file_path, index_col=0)
            if df is None or df.empty:
                continue
            max_need = max(param1, param2) + 1
            if len(df) < max_need:
                rows.append({
                    'key': key,
                    'asset_type': None,
                    'ticker': None,
                    'interval': None,
                    'determined': False,
                    'reason': f'not enough rows: {len(df)} < {max_need}',
                    'target_price': None,
                    'how_many': None,
                    'last_norm_close': df.iloc[-1]['close'] if 'close' in df.columns else None,
                    'timestamp': datetime.now().isoformat(timespec='seconds')
                })
                continue
            restore_info = float(restore_map[key])
            determined, target_price, how_many = Logic_machine(data_df=df, restore_info=restore_info, **params)

            asset_type, ticker, interval = parse_key(key)
            rows.append({
                'key': key,
                'asset_type': asset_type,
                'ticker': ticker,
                'interval': interval,
                'determined': bool(determined),
                'target_price': float(target_price) if determined else None,
                'how_many': float(how_many) if determined else None,
                'last_norm_close': float(df.iloc[-1]['close']) if 'close' in df.columns else None,
                'timestamp': datetime.now().isoformat(timespec='seconds')
            })
        except Exception as e:
            rows.append({
                'key': key,
                'asset_type': None,
                'ticker': None,
                'interval': None,
                'determined': False,
                'reason': str(e),
                'target_price': None,
                'how_many': None,
                'last_norm_close': None,
                'timestamp': datetime.now().isoformat(timespec='seconds')
            })

    out_file = os.path.join(output_dir, 'signals.csv')
    pd.DataFrame(rows).to_csv(out_file, index=False, encoding='utf-8')
    print(f"[OK] 시그널 저장: {out_file} (rows={len(rows)})")
    return out_file


def main():
    parser = argparse.ArgumentParser(description='Step3: 전략 시그널 산출')
    parser.add_argument('--processed-dir', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'processed'))
    parser.add_argument('--output-dir', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'signals'))
    parser.add_argument('--param1', type=int, required=True)
    parser.add_argument('--param2', type=int, required=True)
    parser.add_argument('--param3', type=float, required=True)
    parser.add_argument('--param4', type=float, required=True)
    parser.add_argument('--restore-info-file', type=str, default=None)
    args = parser.parse_args()

    generate_signals(args.processed_dir, args.output_dir, args.param1, args.param2, args.param3, args.param4, args.restore_info_file)


if __name__ == '__main__':
    main()
