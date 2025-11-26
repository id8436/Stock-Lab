from j3_2_personal_back_test.back_test_minute import step01_config
from j3_0_back_test.step02_collect_data_in_DB import collect_minute_info
# 사전 준비
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sqlalchemy import create_engine
engine = create_engine("mysql+pymysql://{user}:{pw}@{domain}/{db}"
                       .format(user=step01_config.db_info['user'],  # sql 계정 입력.
                               domain=step01_config.db_info['host'],  # 도메인 주소
                               pw=step01_config.db_info['password'],  # sql 비밀번호 입력.
                               db=step01_config.db_info['database']  # 연결할 db이름 입력.
                               ))

# tickers_block은 사전이므로 .items()로 순회
for market, ticker_list in step01_config.interest_tickers.items():
    # 시장별로 적절한 브로커 선택
    broker = step01_config.broker_match(market=market)
    print(f"\n{'='*80}")
    print(f"📊 {market} 시장 데이터 수집 시작 (브로커: {broker.__class__.__name__})")
    print(f"{'='*80}")

    for ticker in ticker_list:
        print(f"\n[{market}] {ticker} 분봉 데이터 조회 중...")
        price_df = broker.get_minute_candles(
            ticker=ticker,
            timeframe='1m',
            from_date = step01_config.start_time,
            to_date = step01_config.end_time,
            payment_currency='KRW'
        )
        print(price_df)

        # f-string 사용, df 매개변수명 수정
        table_name = f"{market}_{ticker}"
        print(f"💾 {table_name} 테이블에 저장 중...")
        collect_minute_info.df_upsert_to_table(table_name=table_name, df=price_df, con=engine)