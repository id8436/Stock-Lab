'''
KIS API 범용 GET 요청 클래스.
가능하면 공식 api 문서 제목을 따른다.
'''
from j0_config.step01_import_secret_info import requests

from typing import List, Dict
from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import base_info
import datetime
import pandas as pd


class KISGetClient:
    """KIS API GET 요청을 처리하는 클라이언트 클래스"""

    def __init__(self, token_mgr: TokenManager):
        """
        Args:
            token_mgr: 토큰 관리자 인스턴스
        """
        self.token_mgr = token_mgr
        self.app_key = token_mgr.app_key
        self.app_secret = token_mgr.app_secret

        # 계좌 정보는 TokenManager에서 전달받은 값을 그대로 사용
        self.account_no = token_mgr.account_no
        self.account_prod_cd = token_mgr.account_prod_cd
        self.is_paper = getattr(token_mgr, 'is_paper', False)

    def _request(self,
                 endpoint: str,
                 params: Dict = None,
                 tr_id: str = None,
                 timeout: int = 10) -> Dict:
        """범용 GET 요청. token_mgr.base_url(실전/모의)을 그대로 따른다.
        Args:
            endpoint: API 엔드포인트 (base_url 이후 경로) /경로/ 형태로.
            params: 쿼리 파라미터
            tr_id: 거래ID (필수인 경우)
            timeout: 타임아웃 초
        Returns:
            API 응답 딕셔너리
        Raises:
            RuntimeError: API 오류 시
        """
        if params is None:
            params = {}

        token = self.token_mgr.get_access_token()
        url = f"{self.token_mgr.base_url}{endpoint}"

        headers = {
            "authorization": f"Bearer {token}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "content-type": "application/json; charset=utf-8",
        }

        # tr_id가 필요한 경우 헤더에 추가
        if tr_id:
            headers["tr_id"] = tr_id

        try:
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
            resp.raise_for_status()

            data = resp.json()

            # KIS API 에러 체크
            if data.get("rt_cd") != "0":  # 1이면 실패했다는 의미.
                print(f"전체 API 응답: {data}")
                raise RuntimeError(f"KIS API 오류: {data.get('msg1')} (코드: {data.get('msg_cd')})")

            return data

        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"요청 실패: {str(e)}")

    def get_inquire_daily_price(self,
                                symbol: str,
                                div_code="J",
                                period_code="D",
                                adj_prc_code="1") -> pd.DataFrame:
        """[국내주식] 기본시세 > 주식현재가 일자별

        Args:
            symbol: 종목번호 (6자리)
            div_code: 시장 분류 코드 J : 주식/ETF/ETN, W: ELW
            period_code: 기간분류코드 D : (일)최근 30거래일, W : (주)최근 30주, M : (월)최근 30개월
            adj_prc_code: 0 : 수정주가반영, 1 : 수정주가미반영

        Returns:
            OHLCV 형식의 DataFrame
        """
        endpoint = '/uapi/domestic-stock/v1/quotations/inquire-daily-price'
        tr_id = "FHKST01010400"  # 주식현재가 일자별

        params = {
            "FID_COND_MRKT_DIV_CODE": div_code,
            "FID_INPUT_ISCD": symbol,
            "FID_PERIOD_DIV_CODE": period_code,
            "FID_ORG_ADJ_PRC": adj_prc_code
        }

        data = self._request(endpoint, params, tr_id)

        candles = data.get("output", [])
        print(f"일봉 데이터 {len(candles)}개 정상 수신")
        current_data = pd.DataFrame(candles)

        dataframe = pd.DataFrame({
            'Time': current_data['stck_bsop_date'],
            'Open': pd.to_numeric(current_data['stck_oprc']),
            'High': pd.to_numeric(current_data['stck_hgpr']),
            'Low': pd.to_numeric(current_data['stck_lwpr']),
            'Close': pd.to_numeric(current_data['stck_clpr']),
            'Volume': pd.to_numeric(current_data['acml_vol'])
        })
        dataframe['Time'] = pd.to_datetime(dataframe['Time'], format='%Y%m%d')
        dataframe.set_index('Time', inplace=True)

        return dataframe

    def get_inquire_time_itemchartprice(self,
                                        symbol: str,
                                        time_code: str,
                                        div_code="J",
                                        adj_prc_code="1") -> pd.DataFrame:
        """[국내주식] 기본시세 > 주식현재가 시간대별체결

        오늘의 분봉 최대 30개 가져오기.

        Args:
            symbol: 종목번호 (6자리)
            time_code: 시간단위코드 (예: 143000 = 14시30분00초)
            div_code: 시장 분류 코드 J : 주식/ETF/ETN
            adj_prc_code: 0 : 수정주가반영, 1 : 수정주가미반영

        Returns:
            OHLCV 형식의 DataFrame
        """
        endpoint = '/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice'
        tr_id = "FHKST03010200"

        params = {
            "FID_ETC_CLS_CODE": "",
            "FID_COND_MRKT_DIV_CODE": div_code,
            "FID_INPUT_ISCD": symbol,
            "FID_INPUT_HOUR_1": time_code,
            "FID_PW_DATA_INCU_YN": "Y"
        }

        data = self._request(endpoint, params, tr_id)

        candles = data.get("output2", [])
        print(f"{time_code}분봉 데이터 {len(candles)}개 정상 수신")

        current_data = pd.DataFrame(candles)

        dataframe = pd.DataFrame({
            'Time': current_data['stck_cntg_hour'],
            'Open': pd.to_numeric(current_data['stck_oprc']),
            'High': pd.to_numeric(current_data['stck_hgpr']),
            'Low': pd.to_numeric(current_data['stck_lwpr']),
            'Close': pd.to_numeric(current_data['stck_prpr']),
            'Volume': pd.to_numeric(current_data['cntg_vol'])
        })

        # 시간 형식 변환 (HHMMSS -> datetime)
        today = pd.Timestamp.now().strftime('%Y%m%d')
        dataframe['Time'] = pd.to_datetime(today + dataframe['Time'].astype(str).str.zfill(6),
                                           format='%Y%m%d%H%M%S')
        dataframe.set_index('Time', inplace=True)
        dataframe.sort_index(inplace=True)

        return dataframe

    def get_inquire_time_dailychartprice(self,
                                         symbol: str,
                                         target_date: str,
                                         time_code: str,
                                         adj_prc_code="1",
                                         div_code="J") -> pd.DataFrame:
        """특정 날짜의 분봉 데이터 가져오기.
        API문서 설명엔 최대 120개 분봉 데이터 제공(그냥 120개임. 한 번에 가져올 수가 없다;;ㅜ)
        1년치 데이터에 대해 제공함.
        Args:
            symbol: 종목번호 (6자리)
            target_date: 조회 날짜 (YYYYMMDD 형식, 예: '20250921')
            time_code: 시간단위코드 (예: 152000 = 15시20분00초)
            adj_prc_code: 0 : 수정주가반영, 1 : 수정주가미반영
            div_code: 시장 분류 코드 J : 주식/ETF/ETN

        Returns:
            OHLCV 형식의 DataFrame
        """
        endpoint = '/uapi/domestic-stock/v1/quotations/inquire-time-dailychartprice'
        tr_id = "FHKST03010230"

        params = {
            "FID_COND_MRKT_DIV_CODE": div_code,
            "FID_INPUT_ISCD": symbol,
            "FID_INPUT_HOUR_1": time_code,
            "FID_INPUT_DATE_1": target_date,
            "FID_PW_DATA_INCU_YN": "N",
            "FID_FAKE_TICK_INCU_YN": "N"
        }

        data = self._request(endpoint, params, tr_id)
        candles = data.get("output2", [])
        if not candles:
            print(f"{target_date}는 거래일이 아니거나 데이터가 없습니다.")
            return pd.DataFrame()

        current_data = pd.DataFrame(candles)

        dataframe = pd.DataFrame({
            'Time': current_data['stck_bsop_date'] + current_data['stck_cntg_hour'],
            'Open': pd.to_numeric(current_data['stck_oprc']),
            'High': pd.to_numeric(current_data['stck_hgpr']),
            'Low': pd.to_numeric(current_data['stck_lwpr']),
            'Close': pd.to_numeric(current_data['stck_prpr']),
            'Volume': pd.to_numeric(current_data['cntg_vol'])
        })

        dataframe['Time'] = pd.to_datetime(dataframe['Time'].str.replace(' ', ''), format='%Y%m%d%H%M%S')
        dataframe.set_index('Time', inplace=True)
        dataframe.sort_index(inplace=True)

        return dataframe

    def get_inquire_daily_itemchartprice(self,
                                         symbol: str,
                                         target_date: str = None,
                                         div_code="J") -> pd.DataFrame:
        """일/주/월/년 시세. 아직 안만들었음."""
        return pd.DataFrame()

    def get_inquire_balance(self) -> Dict:
        """[국내주식] 주식잔고조회 - 계좌의 보유 주식 정보 조회

        Returns:
            잔고 정보 딕셔너리 (보유종목, 평가금액, 예수금 등)
        """
        endpoint = base_info.ENDPOINTS["inquire_balance"]
        tr_id = base_info.TR_IDS["INQUIRE_BALANCE"]

        params = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "AFHR_FLPR_YN": "N",  # 시간외단일가여부
            "OFL_YN": "",  # 오프라인여부
            "INQR_DVSN": "02",  # 조회구분 (01: 대출일별, 02: 종목별)
            "UNPR_DVSN": "01",  # 단가구분 (01: 기본)
            "FUND_STTL_ICLD_YN": "N",  # 펀드결제분포함여부
            "FNCG_AMT_AUTO_RDPT_YN": "N",  # 융자금액자동상환여부
            "PRCS_DVSN": "01",  # 처리구분 (00: 전일, 01: 당일)
            "CTX_AREA_FK100": "",  # 연속조회검색조건100
            "CTX_AREA_NK100": ""  # 연속조회키100
        }

        data = self._request(endpoint, params, tr_id)

        # 보유종목 리스트
        holdings = data.get("output1", [])
        # 계좌 요약 정보
        account_summary = data.get("output2", [{}])[0]

        print(f"보유종목 {len(holdings)}개 조회 완료")
        tot_evlu_amt = int(account_summary.get('tot_evlu_amt', 0))
        print(f"총평가금액: {tot_evlu_amt:,}원")

        return {
            "holdings": holdings,
            "summary": account_summary
        }

    def get_inquire_psbl_order(self, symbol: str, order_type: str = "buy") -> Dict:
        """[국내주식] 매수가능조회 - 특정 종목의 매수/매도 가능 수량 조회

        Args:
            symbol: 종목번호 (6자리)
            order_type: "buy" (매수) 또는 "sell" (매도)

        Returns:
            매수/매도 가능 정보 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["inquire_psbl_order"]
        tr_id = base_info.TR_IDS["INQUIRE_PSBL_ORDER"]

        params = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "PDNO": symbol,
            "ORD_UNPR": "0",  # 주문단가 (시장가는 0)
            "ORD_DVSN": "01",  # 주문구분 (01: 시장가, 00: 지정가)
            "CMA_EVLU_AMT_ICLD_YN": "Y",  # CMA평가금액포함여부
            "OVRS_ICLD_YN": "N"  # 해외포함여부
        }

        data = self._request(endpoint, params, tr_id)
        output = data.get("output", {})

        if order_type == "buy":
            max_qty = output.get("ord_psbl_qty", "0")
            print(f"{symbol} 매수가능수량: {max_qty}주")
        else:
            max_qty = output.get("ord_psbl_qty", "0")
            print(f"{symbol} 매도가능수량: {max_qty}주")

        return output
    def get_inquire_daily_ccld(self, inqr_strt_dt: str = None, inqr_end_dt: str = None) -> List[Dict]:
        """[국내주식] 주식 일별 주문 체결 조회 - 특정 기간의 체결된 주문 내역 조회

        Args:
            inqr_strt_dt: 조회시작일자 (YYYYMMDD, None이면 오늘)
            inqr_end_dt: 조회종료일자 (YYYYMMDD, None이면 오늘)

        Returns:
            체결 내역 리스트
        """
        endpoint = base_info.ENDPOINTS["inquire_daily_ccld"]
        tr_id = base_info.TR_IDS["INQUIRE_DAILY_CCLD"]

        # 기본값: 오늘 날짜
        today = datetime.datetime.now().strftime("%Y%m%d")
        if inqr_strt_dt is None:
            inqr_strt_dt = today
        if inqr_end_dt is None:
            inqr_end_dt = today

        params = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "INQR_STRT_DT": inqr_strt_dt,
            "INQR_END_DT": inqr_end_dt,
            "SLL_BUY_DVSN_CD": "00",  # 매도매수구분코드 (00: 전체, 01: 매도, 02: 매수)
            "INQR_DVSN": "00",  # 조회구분 (00: 역순, 01: 정순)
            "PDNO": "",  # 종목번호 (전체 조회시 공백)
            "CCLD_DVSN": "00",  # 체결구분 (00: 전체, 01: 체결, 02: 미체결)
            "ORD_GNO_BRNO": "",  # 주문채번지점번호
            "ODNO": "",  # 주문번호
            "INQR_DVSN_3": "00",  # 조회구분3
            "INQR_DVSN_1": "",  # 조회구분1
            "CTX_AREA_FK100": "",  # 연속조회검색조건100
            "CTX_AREA_NK100": ""  # 연속조회키100
        }

        data = self._request(endpoint, params, tr_id)
        orders = data.get("output1", [])

        print(f"체결 내역 {len(orders)}건 조회 완료")
        return orders

    def get_inquire_pending(self) -> List[Dict]:
        """[국내주식] 주식 미체결 조회 - 체결되지 않은 대기 중인 주문 조회

        Returns:
            미체결 주문 리스트
        """
        endpoint = base_info.ENDPOINTS["inquire_pending"]
        tr_id = base_info.TR_IDS["INQUIRE_PENDING"]

        params = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "CTX_AREA_FK100": "",  # 연속조회검색조건100
            "CTX_AREA_NK100": "",  # 연속조회키100
            "INQR_DVSN_1": "0",  # 조회구분1 (0: 조회순서, 1: 주문순, 2: 종목순)
            "INQR_DVSN_2": "0"   # 조회구분2 (0: 전체, 1: 매도, 2: 매수)
        }

        data = self._request(endpoint, params, tr_id)
        pending_orders = data.get("output", [])

        print(f"미체결 주문 {len(pending_orders)}건 조회 완료")
        return pending_orders

    def get_inquire_price(self, symbol: str) -> Dict:
        """[국내주식] 주식현재가 시세 - 특정 종목의 현재가 정보 조회

        Args:
            symbol: 종목번호 (6자리)

        Returns:
            현재가 정보 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["inquire_price"]
        tr_id = base_info.TR_IDS["INQUIRE_PRICE"]

        params = {
            "FID_COND_MRKT_DIV_CODE": "J",  # 시장분류코드
            "FID_INPUT_ISCD": symbol  # 종목번호
        }

        data = self._request(endpoint, params, tr_id)
        output = data.get("output", {})

        # 주요 정보 출력
        current_price = output.get("stck_prpr", "0")
        change_rate = output.get("prdy_ctrt", "0")
        print(f"{symbol} 현재가: {current_price}원 (전일대비: {change_rate}%)")

        return output

    def get_inquire_asking_price(self, symbol: str) -> Dict:
        """[국내주식] 주식현재가 호가 - 특정 종목의 호가 정보 조회

        Args:
            symbol: 종목번호 (6자리)

        Returns:
            호가 정보 딕셔너리 (매도호가, 매수호가 등)
        """
        endpoint = base_info.ENDPOINTS["inquire_asking_price"]
        tr_id = base_info.TR_IDS["INQUIRE_ASKING_PRICE"]

        params = {
            "FID_COND_MRKT_DIV_CODE": "J",  # 시장분류코드
            "FID_INPUT_ISCD": symbol  # 종목번호
        }

        data = self._request(endpoint, params, tr_id)
        output = data.get("output1", {})

        # 매도/매수 호가 정보
        ask_price1 = output.get("askp1", "0")  # 매도호가1
        bid_price1 = output.get("bidp1", "0")  # 매수호가1
        print(f"{symbol} 매도1호가: {ask_price1}원, 매수1호가: {bid_price1}원")

        return output



if __name__ == "__main__":
    tm = TokenManager()
    client = KISGetClient(tm)  # 클라이언트 인스턴스 생성

    ## 된 것은 주석처리.
    # # 당일일봉. 삼성전자. 예시.
    # bars_df = client.get_inquire_daily_price(symbol="005930")
    # print(bars_df)

    # # 당일분봉 데이터.
    # minute_df = client.get_inquire_time_itemchartprice(symbol="005930", time_code="143000")
    # print("\n오늘의 30분봉 데이터:")
    # print(minute_df)

    # # 특정 날짜의 전체 분봉
    # daily_minute_df = client.get_inquire_time_dailychartprice(symbol="005930", target_date="20250924", time_code="153000")
    # print("\n분봉 데이터:")
    # print(daily_minute_df)

    # 잔고 조회 테스트
    print("\n=== 잔고 조회 ===")
    balance = client.get_inquire_balance()
    print(f"\n보유종목 수: {len(balance['holdings'])}")

    # 매수가능조회 테스트
    print("\n=== 매수가능조회 (삼성전자) ===")
    psbl = client.get_inquire_psbl_order("005930", "buy")
    ord_psbl_cash = int(psbl.get('ord_psbl_cash', 0))
    print(f"매수가능금액: {ord_psbl_cash:,}원")

    # 체결 조회 테스트
    print("\n=== 체결 조회 (최근 1일) ===")
    today = datetime.datetime.now().strftime("%Y%m%d")
    ccld_orders = client.get_inquire_daily_ccld(today, today)
    print(f"최근 1일 체결 건수: {len(ccld_orders)}")

    # 미체결 조회 테스트
    print("\n=== 미체결 조회 ===")
    pending_orders = client.get_inquire_pending()
    print(f"현재 미체결 주문 수: {len(pending_orders)}")

    # 현재가 조회 테스트
    print("\n=== 현재가 조회 (삼성전자) ===")
    current_price = client.get_inquire_price("005930")
    stck_prpr = int(current_price.get('stck_prpr', 0))
    print(f"삼성전자 현재가: {stck_prpr:,}원")

    # 호가 조회 테스트
    print("\n=== 호가 조회 (삼성전자) ===")
    asking_price = client.get_inquire_asking_price("005930")
    askp1 = int(asking_price.get('askp1', 0))
    bidp1 = int(asking_price.get('bidp1', 0))
    print(f"(테스트용)삼성전자 매도1호가: {askp1:,}원, 매수1호가: {bidp1:,}원")
