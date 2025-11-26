import argparse
import json
import os
import glob
import pandas as pd
from typing import Dict

from j1_data_pipeline.step02_preprocessing.from_data import normalize_final_to_one


def process_files(input_dir: str, output_dir: str, method: str = 'normalize_final_to_one') -> Dict[str, float]:
    os.makedirs(output_dir, exist_ok=True)
    restore_map: Dict[str, float] = {}

    csv_files = glob.glob(os.path.join(input_dir, '*.csv'))
    if not csv_files:
        print(f"[WARN] 입력 CSV가 없습니다: {input_dir}")

    for file_path in csv_files:
        try:
            df = pd.read_csv(file_path, index_col=0)
            if df is None or df.empty:
                print(f"[WARN] 빈 데이터: {file_path}")
                continue
            if method == 'normalize_final_to_one':
                processed_df, restore_info = normalize_final_to_one(df)
            else:
                print(f"[WARN] 미지원 전처리 방법: {method}, 스킵: {file_path}")
                continue

            base = os.path.basename(file_path)
            out_path = os.path.join(output_dir, base)
            processed_df.to_csv(out_path, encoding='utf-8')

            # key는 파일명(확장자 제외)로 보관
            key = os.path.splitext(base)[0]
            restore_map[key] = float(restore_info)
            print(f"[OK] 전처리 저장: {out_path}; restore_info={restore_info}")
        except Exception as e:
            print(f"[ERROR] 처리 실패: {file_path}: {e}")

    # restore_info.json 저장
    restore_file = os.path.join(output_dir, 'restore_info.json')
    with open(restore_file, 'w', encoding='utf-8') as f:
        json.dump(restore_map, f, ensure_ascii=False, indent=2)
    print(f"[OK] 복원정보 저장: {restore_file}")

    return restore_map


essage = """
예시:
python step2_filter.py --input-dir outputs\data --output-dir outputs\processed --method normalize_final_to_one
"""

def main():
    parser = argparse.ArgumentParser(description="Step2: 전처리/필터 적용", epilog=essage)
    parser.add_argument('--input-dir', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'data'))
    parser.add_argument('--output-dir', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'processed'))
    parser.add_argument('--method', type=str, default='normalize_final_to_one', choices=['normalize_final_to_one'])
    args = parser.parse_args()

    process_files(args.input_dir, args.output_dir, args.method)


if __name__ == '__main__':
    main()
