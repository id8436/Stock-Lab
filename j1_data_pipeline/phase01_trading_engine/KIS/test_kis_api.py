"""
KIS API 전체 기능 테스트 스크립트
모든 GET/POST API 메서드를 순차적으로 테스트
"""
import datetime
from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS.kis_get_request import KISGetClient
from j1_data_pipeline.phase01_trading_engine.KIS.kis_post_request import KISPostClient
from j1_data_pipeline.phase01_trading_engine.KIS.client import KISBroker


def test_token_manager():
    """토큰 관리자 테스트"""
    print("=" * 80)
    print("1. TokenManager 테스트")
    print("=" * 80)

    # 기본 계좌로 초기화
    tm = TokenManager()
    print(f"✓ 기본 계좌번호: {tm.account_no}-{tm.account_prod_cd}")

    # 토큰 발급 테스트
    token = tm.get_access_token()
    print(f"✓ 토큰 발급 성공: {token[:20]}...")

    # 다른 계좌로 초기화 (예시 - 실제 계좌번호로 테스트)
    # tm2 = TokenManager(account_no="12345678-01")
    # print(f"✓ 다른 계좌: {tm2.account_no}-{tm2.account_prod_cd}")

    print("\n✅ TokenManager 테스트 완료\n")
    return tm


def test_get_client(token_mgr):
    """GET 요청 클라이언트 테스트"""
    print("=" * 80)
    print("2. KISGetClient 테스트")
    print("=" * 80)

    client = KISGetClient(token_mgr)
    test_symbol = "005930"  # 삼성전자

    # 2-1. 일봉 데이터 조회
    print("\n[2-1] 일봉 데이터 조회")
    try:
        daily_df = client.get_inquire_daily_price(symbol=test_symbol)
        print(f"✓ 일봉 데이터 {len(daily_df)}개 조회 성공")
        print(daily_df.tail(3))
    except Exception as e:
        print(f"✗ 일봉 조회 실패: {e}")

    # 2-2. 분봉 데이터 조회 (오늘)
    print("\n[2-2] 당일 분봉 데이터 조회")
    try:
        minute_df = client.get_inquire_time_itemchartprice(
            symbol=test_symbol,
            time_code="153000"
        )
        print(f"✓ 당일 분봉 {len(minute_df)}개 조회 성공")
        print(minute_df.tail(3))
    except Exception as e:
        print(f"✗ 분봉 조회 실패: {e}")

    # 2-3. 특정 날짜 분봉 조회
    print("\n[2-3] 특정 날짜 분봉 데이터 조회")
    try:
        yesterday = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y%m%d")
        daily_minute_df = client.get_inquire_time_dailychartprice(
            symbol=test_symbol,
            target_date=yesterday,
            time_code="153000"
        )
        print(f"✓ {yesterday} 분봉 {len(daily_minute_df)}개 조회 성공")
    except Exception as e:
        print(f"✗ 특정날짜 분봉 조회 실패: {e}")

    # 2-4. 잔고 조회
    print("\n[2-4] 계좌 잔고 조회")
    try:
        balance = client.get_inquire_balance()
        print(f"✓ 보유종목 {len(balance['holdings'])}개")
        print(f"✓ 총평가금액: {balance['summary'].get('tot_evlu_amt', 0):,}원")
        print(f"✓ 예수금: {balance['summary'].get('dnca_tot_amt', 0):,}원")
    except Exception as e:
        print(f"✗ 잔고 조회 실패: {e}")

    # 2-5. 매수가능조회
    print("\n[2-5] 매수가능 조회")
    try:
        psbl = client.get_inquire_psbl_order(test_symbol, "buy")
        print(f"✓ {test_symbol} 매수가능수량: {psbl.get('ord_psbl_qty', 0)}주")
        print(f"✓ 매수가능금액: {psbl.get('ord_psbl_cash', 0):,}원")
    except Exception as e:
        print(f"✗ 매수가능조회 실패: {e}")

    # 2-6. 체결 조회
    print("\n[2-6] 주문 체결 내역 조회")
    try:
        today = datetime.datetime.now().strftime("%Y%m%d")
        ccld_orders = client.get_inquire_daily_ccld(today, today)
        print(f"✓ 오늘 체결된 주문: {len(ccld_orders)}건")
        if ccld_orders:
            print(f"  - 최근 체결: {ccld_orders[0].get('prdt_name', 'N/A')}")
    except Exception as e:
        print(f"✗ 체결 조회 실패: {e}")

    # 2-7. 미체결 조회
    print("\n[2-7] 미체결 주문 조회")
    try:
        pending_orders = client.get_inquire_pending()
        print(f"✓ 미체결 주문: {len(pending_orders)}건")
        if pending_orders:
            print(f"  - 첫번째 미체결: {pending_orders[0].get('prdt_name', 'N/A')}")
    except Exception as e:
        print(f"✗ 미체결 조회 실패: {e}")

    # 2-8. 현재가 조회
    print("\n[2-8] 종목 현재가 조회")
    try:
        price_info = client.get_inquire_price(test_symbol)
        current_price = price_info.get("stck_prpr", "0")
        change_rate = price_info.get("prdy_ctrt", "0")
        print(f"✓ {test_symbol} 현재가: {current_price}원")
        print(f"✓ 전일대비: {change_rate}%")
    except Exception as e:
        print(f"✗ 현재가 조회 실패: {e}")

    # 2-9. 호가 조회
    print("\n[2-9] 종목 호가 조회")
    try:
        asking_info = client.get_inquire_asking_price(test_symbol)
        ask1 = asking_info.get("askp1", "0")
        bid1 = asking_info.get("bidp1", "0")
        print(f"✓ {test_symbol} 매도1호가: {ask1}원")
        print(f"✓ {test_symbol} 매수1호가: {bid1}원")
    except Exception as e:
        print(f"✗ 호가 조회 실패: {e}")

    print("\n✅ KISGetClient 테스트 완료\n")
    return client


def test_post_client(token_mgr):
    """POST 요청 클라이언트 테스트 (주의: 실제 주문 발생!)"""
    print("=" * 80)
    print("3. KISPostClient 테스트")
    print("=" * 80)
    print("⚠️  실제 주문 테스트는 매우 신중하게 진행하세요!")
    print("⚠️  모의투자 계좌에서만 테스트하세요!")

    client = KISPostClient(token_mgr)
    test_symbol = "005930"  # 삼성전자

    # 주문 기능 테스트는 주석 처리 (실수 방지)
    print("\n[3-1] 주문 기능 (테스트 비활성화)")
    print("  - market_buy_order()")
    print("  - market_sell_order()")
    print("  - limit_buy_order()")
    print("  - limit_sell_order()")
    print("  - cancel_order()")
    print("  - modify_order()")
    print("  ⚠️ 실제 주문은 신중하게 테스트하세요!")

    # 실제로 테스트하려면 아래 주석을 해제하고 사용
    """
    # 예시: 지정가 매수 주문 (1주, 60000원)
    try:
        result = client.limit_buy_order(test_symbol, 1, 60000)
        order_no = result.get("output", {}).get("ODNO")
        print(f"✓ 지정가 매수 주문 성공: {order_no}")
        
        # 주문 취소 테스트
        if order_no:
            cancel_result = client.cancel_order(test_symbol, order_no, 1, "00")
            print(f"✓ 주문 취소 성공")
    except Exception as e:
        print(f"✗ 주문 실패: {e}")
    """

    print("\n✅ KISPostClient 테스트 완료 (실제 주문 제외)\n")
    return client


def test_broker_client():
    """KISBroker 통합 클라이언트 테스트"""
    print("=" * 80)
    print("4. KISBroker 통합 테스트")
    print("=" * 80)

    # 기본 계좌로 초기화
    broker = KISBroker()
    test_symbol = "005930"

    # 4-1. 연결 테스트
    print("\n[4-1] API 연결 테스트")
    print(f"✓ 토큰: {broker.token[:20]}...")

    # 4-2. 잔고 조회
    print("\n[4-2] 잔고 조회 (통합)")
    try:
        balance = broker.get_balance()
        print(f"✓ 현금: {balance['cash']:,.0f}원")
        print(f"✓ 총평가금액: {balance['total_value']:,.0f}원")
        print(f"✓ 보유종목: {len(balance['holdings'])}개")
    except Exception as e:
        print(f"✗ 잔고 조회 실패: {e}")

    # 4-3. 포지션 조회
    print("\n[4-3] 포지션 조회")
    try:
        positions = broker.get_positions()
        print(f"✓ 포지션 수: {len(positions)}개")
        for pos in positions[:3]:  # 최대 3개만 출력
            print(f"  - {pos['symbol']}: {pos['qty']}주 @{pos['avg_price']:.0f}원")
    except Exception as e:
        print(f"✗ 포지션 조회 실패: {e}")

    # 4-4. 분봉 데이터 조회
    print("\n[4-4] 분봉 데이터 조회 (통합)")
    try:
        candles = broker.get_minute_candles(test_symbol, timeframe="1m", count=10)
        print(f"✓ 분봉 데이터 {len(candles)}개 조회 성공")
        if candles:
            print(f"  - 최신: {candles[0]['timestamp']} Close: {candles[0]['close']}")
    except Exception as e:
        print(f"✗ 분봉 조회 실패: {e}")

    # 4-5. 주문 기능 (테스트 비활성화)
    print("\n[4-5] 주문 기능 (테스트 비활성화)")
    print("  - market_buy()")
    print("  - market_sell()")
    print("  - limit_buy()")
    print("  - limit_sell()")
    print("  - cancel_order()")
    print("  ⚠️ 실제 주문은 신중하게 테스트하세요!")

    print("\n✅ KISBroker 테스트 완료\n")
    return broker


def test_multi_account():
    """여러 계좌 동시 관리 테스트"""
    print("=" * 80)
    print("5. 다중 계좌 관리 테스트")
    print("=" * 80)

    # 기본 계좌
    broker1 = KISBroker()
    print(f"✓ 계좌1: {broker1.token_manager.account_no}-{broker1.token_manager.account_prod_cd}")

    # 다른 계좌 (실제 계좌가 있다면)
    # broker2 = KISBroker(account_no="12345678-01")
    # print(f"✓ 계좌2: {broker2.token_manager.account_no}-{broker2.token_manager.account_prod_cd}")

    print("\n✅ 다중 계좌 관리 테스트 완료\n")


def main():
    """전체 테스트 실행"""
    print("\n" + "=" * 80)
    print("KIS API 전체 기능 테스트 시작")
    print("=" * 80 + "\n")

    start_time = datetime.datetime.now()

    try:
        # 1. TokenManager 테스트
        token_mgr = test_token_manager()

        # 2. GET 요청 테스트
        get_client = test_get_client(token_mgr)

        # 3. POST 요청 테스트
        post_client = test_post_client(token_mgr)

        # 4. Broker 통합 테스트
        broker = test_broker_client()

        # 5. 다중 계좌 테스트
        test_multi_account()

        # 완료
        end_time = datetime.datetime.now()
        elapsed = (end_time - start_time).total_seconds()

        print("=" * 80)
        print(f"✅ 모든 테스트 완료! (소요시간: {elapsed:.2f}초)")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ 테스트 실패: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

