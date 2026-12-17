"""
DB 데이터 수집 스크립트

백테스트를 위한 분봉 데이터를 DB에 수집합니다.
API 요청 횟수 제한과 시간 절약을 위해 DB에 미리 저장하여 사용합니다.
"""

def collect_all_data(ticker_list,
                     start_time, end_time,
                     db_client, broker_match,
                     timeframe: str = '5m'):
    """설정된 모든 종목의 데이터를 수집하여 DB에 저장

    Args:
        ticker_list: 데이터를 수집할 종목 사전 {market: [ticker1, ticker2, ...]}
        start_time: 데이터 수집 시작 시간 (str, 'YYYY-MM-DD HH:MM:SS')
        end_time: 데이터 수집 종료 시간 (str, 'YYYY-MM-DD HH:MM:SS')
        db_client: UnifiedClient 인스턴스
        broker_match: 시장별 브로커를 반환하는 함수 (market -> broker)
        timeframe: 분봉 단위 (기본 '5m').
            yfinance 제한 - 1m: 최근 7일 / 5m·15m·30m: 최근 60일 / 60m: 최근 730일.
            NASDAQ 등 해외주식을 오래된 기간으로 수집할 때는 '5m' 이상을 사용하세요.
    """

    print(f"\n{'='*80}")
    print(f" 데이터 수집 시작")
    print(f"{'='*80}")
    print(f" 기간: {start_time} ~ {end_time}")
    print(f" DB: {db_client.db_type}\n")

    # tickers_block은 사전이므로 .items()로 순회
    for market, ticker_symbols in ticker_list.items():
        # 시장별로 적절한 브로커 선택
        broker = broker_match(market=market)
        print(f"\n{'='*80}")
        print(f" {market} 시장 데이터 수집 시작 (브로커: {broker.__class__.__name__})")
        print(f"{'='*80}")

        market_success = 0

        for ticker in ticker_symbols:
            try:
                # API로 데이터 조회
                price_df = broker.get_minute_candles(
                    ticker=ticker,
                    timeframe=timeframe,
                    from_date=start_time,
                    to_date=end_time,
                )

                if price_df is not None and not price_df.empty:
                    # DB에 저장
                    db_client.upsert_data(
                        market=market,
                        ticker=ticker,
                        df=price_df,
                        timeframe=timeframe,
                    )
                    market_success += 1
            except Exception as e:
                print(f"❌ [{market}:{ticker}] {e}")
                import traceback
                traceback.print_exc()
                continue

        if market_success == 0:
            print(f"⚠️ [{market}] 저장된 종목이 없습니다. 날짜 구간/브로커 API 지원 범위를 확인하세요.")

    print(f"\n{'='*80}")
    print(f"✅ 데이터 수집 완료")
    print(f"{'='*80}")

    # 최종 통계
    print(f"\n 수집 결과:")
    tables = db_client.get_tables()
    print(f"  총 테이블 수: {len(tables)}개")
    for table in tables[:10]:  # 처음 10개만 표시
        print(f"  - {table}")
    if len(tables) > 10:
        print(f"  ... 외 {len(tables) - 10}개")


if __name__ == "__main__":
    # 테스트용 임의 값들. 기본적으로 example의 config를 사용했다.
    from legacy.macd_gradient_norm import step01_config
    print(" 테스트 모드 - 임의 값들로 데이터 수집 테스트")

    # 테스트용 설정: accounts에서 market->ticker_list로 변환
    test_ticker_list = {}
    for _acc in step01_config.accounts.values():
        _m = _acc['market']
        _buy = _acc.get('buy_watch_tickers', [])
        _sell = _acc.get('sell_watch_tickers') or _buy
        _watch = list(dict.fromkeys(_buy + _sell))
        test_ticker_list.setdefault(_m, []).extend(
            t for t in _watch if t not in test_ticker_list.get(_m, [])
        )

    test_start_time = '2025-12-01 00:00:00'
    test_end_time = '2025-12-01 01:00:00'  # 1시간만 테스트

    # DB 매니저 생성
    test_db_client = UnifiedDBClient(db_config_getter=step01_config.get_db_config)

    # 브로커 매칭
    _market_broker = {}
    for _acc_name, _acc in step01_config.accounts.items():
        _m = _acc['market']
        if _m not in _market_broker:
            _market_broker[_m] = step01_config.broker_match(_acc_name)
    test_broker_match = lambda market: _market_broker.get(market)

    print(f" 테스트 설정:")
    print(f"  종목: {test_ticker_list}")
    print(f"  기간: {test_start_time} ~ {test_end_time}")
    print(f"  DB: {test_db_client.db_type}")

    try:
        collect_all_data(test_ticker_list, test_start_time, test_end_time,
                         test_db_client,
                         test_broker_match)
        print("✅ 테스트 완료!")
    except Exception as e:
        print(f"❌ 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
