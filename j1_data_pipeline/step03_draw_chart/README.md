이 폴더에는 Plotly로 캔들차트를 그리는 간단한 스크립트가 있습니다.

파일:
- candlestick.py: DataFrame 또는 CSV에서 캔들차트(및 선택적으로 거래량)를 그려 HTML로 저장하는 함수.
- run_candlestick.py: 샘플 CSV로 실행하는 간단한 CLI 래퍼.
- sample_data.csv: 실행 테스트용 더미 데이터.
- requirements.txt: 이 모듈에 필요한 패키지 목록(pandas, plotly).

사용 예:

윈도우(cmd.exe)에서:
python run_candlestick.py --csv sample_data.csv --out results/candlestick_test.html

requirements:
- pandas
- plotly

필요하면 PNG로 내보내는 기능(예: kaleido)을 추가할 수 있습니다.
