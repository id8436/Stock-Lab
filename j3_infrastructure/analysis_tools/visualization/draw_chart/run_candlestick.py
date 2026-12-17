import os
import sys
import argparse

# 실행 파일 위치를 import 경로에 먼저 추가하여 같은 폴더의 ���듈을 안정적으로 import합니다.
sys.path.insert(0, os.path.dirname(__file__))

from candlestick import read_csv_and_plot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', help='input CSV path', default=os.path.join(os.path.dirname(__file__), 'sample_data.csv'))
    parser.add_argument('--out', help='output HTML path', default=os.path.join(os.path.dirname(__file__), 'tunning_results', 'candlestick_test.html'))
    parser.add_argument('--title', help='chart title', default='Sample Candlestick')
    args = parser.parse_args()

    out = read_csv_and_plot(args.csv, args.out, args.title)
    print('Saved chart to', out)


if __name__ == '__main__':
    main()
