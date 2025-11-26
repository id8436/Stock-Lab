from j1_data_pipeline.step00_trading_engine.base_client_frame import BrokerBase
from typing import Dict, Any, List
from datetime import datetime, timedelta
from j1_data_pipeline.step00_trading_engine.KIS.auth_manager import TokenManager
from j0_personal_setting import secret
from j1_data_pipeline.step00_trading_engine.KIS.kis_get_request import KISGetClient
from j1_data_pipeline.step00_trading_engine.KIS.kis_post_request import KISPostClient
import pandas as pd
from j1_data_pipeline.step01_get_origin_data.market_info import MARKET_INFOS

class KISBroker(BrokerBase):
    """한국투자증권 API 브로커 클라이언트"""
    # 수수료 정책.
    commission_rate = 0.0025  ### 모름;
    flat_fee = 0  # 모름;;
    minimum_fee = 0  # 모름;
    price_unit_rules = {  # 금액 단위 (무조건 정수)
        (0, float('inf')): 0,
    }
    coin_unit_rules = {  # 수량 단위 (무조건 정수)
        (0, float('inf')): 0,
    }
    def __init__(self, app_key=secret.KIS_API_Key,
                 app_secret=secret.KIS_API_Secret,
                 account_no: str = secret.KIS_my_account
                 ):
        self.app_key = app_key
        self.app_secret_key = app_secret
        self.token_manager = TokenManager(app_key=app_key, app_secret=app_secret, account_no=account_no)
        self.token = self.connect()

        # GET/POST 요청 클라이언트 초기화.(기본 정보는 토큰메니저에 담아 두고 관리)
        self.get_client = KISGetClient(token_mgr=self.token_manager)
        self.post_client = KISPostClient(token_mgr=self.token_manager)

    # 필수 공통 메서드 -------------------------------------------------
    def connect(self):
        """API 연결 및 토큰 획득"""
        try:
            return self.token_manager.get_access_token()
        except Exception as e:
            print(f'토큰 연결 실패: {e}')
            return False

    def get_balance(self) -> pd.DataFrame:
        """계좌 잔고 조회 (DataFrame 반환)"""
        try:
            balance_data = self.get_client.get_inquire_balance()

            # 보유종목이 없으면 빈 DataFrame 반환
            if not balance_data["holdings"]:
                print("보유 종목 없음")
                return pd.DataFrame(columns=["종목코드", "종목명", "보유수량", "평균매입가", "현재가", "평가금액", "평가손익", "손익률(%)"])

            # DataFrame 생성
            df = pd.DataFrame([
                {
                    "종목코드": h.get("pdno"),
                    "종목명": h.get("prdt_name"),
                    "보유수량": float(h.get("hldg_qty", 0)),
                    "평균매입가": float(h.get("pchs_avg_pric", 0)),
                    "현재가": float(h.get("prpr", 0)),
                    "평가금액": float(h.get("evlu_amt", 0)),
                    "평가손익": float(h.get("evlu_pfls_amt", 0)),
                    "손익률(%)": float(h.get("evlu_pfls_rt", 0))
                }
                for h in balance_data["holdings"]
            ])

            # 계좌 요약 정보 출력
            cash = float(balance_data["summary"].get("dnca_tot_amt", 0))
            total_value = float(balance_data["summary"].get("tot_evlu_amt", 0))

            print(f"\n{'=' * 80}")
            print(f"💰 예수금: {cash:>15,.0f}원 | 📊 총평가금액: {total_value:>15,.0f}원")
            print(f"{'=' * 80}\n")

            return df

        except Exception as e:
            print(f"잔고 조회 실패: {e}")
            return pd.DataFrame()


    def market_buy(self, ticker: str, qty: float) -> Dict[str, Any]:
        """시장가 매수 주문"""
        try:
            result = self.post_client.market_buy_order(ticker, int(qty))
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker,
                "qty": qty,
                "type": "market_buy"
            }
        except Exception as e:
            print(f"시장가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def market_sell(self, ticker: str, qty: float) -> Dict[str, Any]:
        """시장가 매도 주문"""
        try:
            result = self.post_client.market_sell_order(ticker, int(qty))
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker,
                "qty": qty,
                "type": "market_sell"
            }
        except Exception as e:
            print(f"시장가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수 주문"""
        try:
            result = self.post_client.limit_buy_order(ticker, int(qty), int(price))
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker,
                "qty": qty,
                "price": price,
                "type": "limit_buy"
            }
        except Exception as e:
            print(f"지정가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도 주문"""
        try:
            result = self.post_client.limit_sell_order(ticker, int(qty), int(price))
            return {
                "success": True,
                "order_id": result.get("output", {}).get("ODNO"),
                "ticker": ticker,
                "qty": qty,
                "price": price,
                "type": "limit_sell"
            }
        except Exception as e:
            print(f"지정가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def get_minute_candles(self, ticker: str, timeframe: str = "1m", count: int = 120,
                           from_date: str = None,  # "2025-09-19" 형태. from_date 이전 데이터는 제외(count와 함께 있으면 count무시.)
                           to_date: str = None,    # "2025-10-15 20:48:00" 형태. 조회 종료 시점
                           **kwargs,  # 불필요한 변수 받는 용.
                           ) -> pd.DataFrame:
        """분봉 데이터 조회. count만큼 api 여러 번 호출하여 데이터 합쳐서 반환.
        목적 시간으로부터 과거 데이터를 거슬러올라감.

        Args:
            ticker: 종목번호
            timeframe: 시간프레임 (현재는 1분봉만 지원)
            count: 가져올 캔들 개수
            from_date: 조회 시작 날짜 (YYYY-MM-DD, 이 날짜 이전 데이터는 제외)
            to_date: 조회 종료 시점 (YYYY-MM-DD, 기본값: 오늘)
            time_code: 시간 코드 (HH:mm:ss, 기본값: 현재 시간)

        Returns:
            DataFrame (컬럼: timestamp(index), open, high, low, close, volume)
        """
        # 입력 형식 변환: YYYY-MM-DD -> YYYYMMDD, HH:mm:ss -> HHmmss 그리고 날짜와 시간을 나눈다.
        if to_date is None:
            to_date = datetime.now().strftime("%Y%m%d")
        else:
            to_date, time_code = to_date.split()
            to_date = to_date.replace("-", "")  # "2025-10-15" -> "20251015"
        if time_code is None:
            time_code = datetime.now().strftime("%H%M%S")
        else:
            time_code = time_code.replace(":", "")  # "15:30:00" -> "153000"

        if from_date is not None:
            count = float('inf')  # from_date가 있으면 무한대로 설정

        all_candles = pd.DataFrame()
        max_retries = 10  # 최대 재시도 횟수

        # KIS API는 한 번에 최대 120개 분봉만 제공. 과거 데이터 합쳐 제공하기.
        while len(all_candles) < count and max_retries > 0:
            # 특정 날짜의 분봉 데이터 조회
            df = self.get_client.get_inquire_time_dailychartprice(
                symbol=ticker,
                target_date=to_date,
                time_code=time_code
            )
            if df.empty:
                prev_date = datetime.strptime(to_date, "%Y%m%d") - timedelta(days=1)
                to_date = prev_date.strftime("%Y%m%d")
                time_code = MARKET_INFOS['KOSPI'].close_time.strftime("%H%M%S")
                max_retries -= 1
                continue

            # from_date가 지정된 경우, 해당 날짜 이전 데이터 필터링
            if from_date is not None:
                oldest_date = df.index[0].strftime("%Y-%m-%d %H:%M:%S")
                if oldest_date < from_date:
                    print(f"⚠️ {from_date} 이전 데이터 도달. 조회 종료")

                    # from_date 이후의 데이터만 남기고 종료
                    df = df[df.index >= pd.to_datetime(from_date)]
                    # 아래와 동일한, 합치기 과정.
                    all_candles = pd.concat([all_candles, df])
                    all_candles = all_candles[~all_candles.index.duplicated(keep='last')]  # 중복인덱스 합치기.
                    break

            all_candles = pd.concat([all_candles, df])
            all_candles = all_candles[~all_candles.index.duplicated(keep='last')]  # 중복인덱스 합치기.

            # df의 마지막(가장 오래된) 타임스탬프 추출하여 다음 조회 시작점으로 설정
            to_date = df.index[0].strftime("%Y%m%d")  # df는 시간순 정렬되어 있음
            time_code = df.index[0].strftime("%H%M%S")
            if len(df) <= 110:  # 데이터가 110개 이하면 하루 전으로 이동
                prev_date = datetime.strptime(to_date, "%Y%m%d") - timedelta(days=1)
                to_date = prev_date.strftime("%Y%m%d")
                time_code = MARKET_INFOS['KOSPI'].close_time.strftime("%H%M%S")  # 장 마감 시간
            else:
                to_date = df.index[0].strftime("%Y%m%d")
                time_code = df.index[0].strftime("%H%M%S")

        # 최종 정렬 및 개수 맞추기
        all_candles = all_candles.sort_index(ascending=True)
        # count가 무한대가 아니면 개수 제한
        if count != float('inf'):
            all_candles = all_candles.tail(int(count))
        return all_candles


    def cancel_order(self, order_id: str) -> bool:
        """주문 취소

        Args:
            order_id: 원주문번호 (형식: "symbol:order_no:qty:order_type")

        Returns:
            취소 성공 여부
        """
        try:
            # order_id에서 필요한 정보 추출
            parts = order_id.split(":")
            if len(parts) != 4:
                print(f"잘못된 order_id 형식: {order_id}")
                return False

            symbol, order_no, qty, order_type = parts

            result = self.post_client.cancel_order(
                symbol=symbol,
                org_order_no=order_no,
                order_qty=int(qty),
                order_type=order_type
            )

            print(f"주문 취소 성공: {order_id}")
            return True

        except Exception as e:
            print(f"주문 취소 실패: {e}")
            return False


if __name__ == '__main__':  # 간단 테스트
    b = KISBroker()
    b.connect()
    print(b.token)

    # DataFrame으로 잔고 조회
    balance_df = b.get_balance()
    # 잔고 조회 결과를 tabulate로 깔끔하게 출력    # 표시용 DataFrame 생성 (숫자 포맷팅 - float 유지)
    if not balance_df.empty:
        display_df = balance_df.copy()
        # 정수로 표시할 항목
        display_df['보유수량'] = display_df['보유수량'].apply(lambda x: f"{int(x):>10,}")
        display_df['평균매입가'] = display_df['평균매입가'].apply(lambda x: f"{int(x):>12,}")
        display_df['현재가'] = display_df['현재가'].apply(lambda x: f"{int(x):>12,}")
        display_df['평가금액'] = display_df['평가금액'].apply(lambda x: f"{int(x):>14,}")
        display_df['평가손익'] = display_df['평가손익'].apply(lambda x: f"{int(x):>+14,}")
        display_df['손익률(%)'] = display_df['손익률(%)'].apply(lambda x: f"{x:>+10.2f}")
        from tabulate import tabulate
        print("\n잔고 조회 결과:")
        print(tabulate(display_df, headers='keys', tablefmt='grid', showindex=False))

    #
    # # pandas 출력 옵션 설정 (DataFrame 전체 보기)
    # pd.set_option('display.max_rows', None)  # 최대 행 수 제한 없음
    # pd.set_option('display.max_columns', None)  # 최대 열 수 제한 없음
    # pd.set_option('display.width', None)  # 출력 너비 제한 없음
    # pd.set_option('display.max_colwidth', None)  # 열 너비 제한 없음

    # 분봉 조회 테스트    # 삼성전자(005930) 분봉 조회
    print('분봉조회-----------------')
    test_symbol = "005930"
    test_count = 3000
    candles = b.get_minute_candles(ticker=test_symbol, timeframe="1m", count=test_count,
                                   from_date="2025-10-01 09:01:00", to_date="2025-10-01 09:26:00")
    print(candles)
