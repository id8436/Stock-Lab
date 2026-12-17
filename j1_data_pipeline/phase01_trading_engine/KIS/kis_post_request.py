'''
KIS API 범용 POST 요청 클래스.
가능하면 공식 api 문서 제목을 따른다.
실전 거래용. 백테스팅은 j3_0_back_test/test_machine 사용.
'''
from j0_config.step01_import_secret_info import requests

from typing import Dict
from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import base_info


class KISPostClient:
    """KIS API POST 요청을 처리하는 클라이언트 클래스 (실전용)"""

    def __init__(self, token_mgr: TokenManager):
        """
        Args:
            token_mgr: 토큰 관리자 인스턴스
        """
        self.token_mgr = token_mgr
        self.app_key = token_mgr.app_key
        self.app_secret = token_mgr.app_secret

        # 계좌 정보는 TokenManager에서 가져옴
        self.account_no = token_mgr.account_no
        self.account_prod_cd = token_mgr.account_prod_cd
        # is_paper=True면 모의투자 TR_ID(V-prefix)를 사용한다.
        self.is_paper = getattr(token_mgr, 'is_paper', False)

    def _request(self,
                 endpoint: str,
                 data: Dict = None,
                 tr_id: str = None,
                 timeout: int = 10) -> Dict:
        """범용 POST 요청

        Args:
            endpoint: API 엔드포인트 (base_url 이후 경로)
            data: 요청 데이터
            tr_id: 거래ID (필수인 경우)
            timeout: 타임아웃 초

        Returns:
            API 응답 딕셔너리

        Raises:
            RuntimeError: API 오류 시
        """
        if data is None:
            data = {}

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
            resp = requests.post(url, headers=headers, json=data, timeout=timeout)
            resp.raise_for_status()
            response_data = resp.json()

            # KIS API 에러 체크
            if response_data.get("rt_cd") != "0":
                print(f"전체 API 응답: {response_data}")
                raise RuntimeError(f"KIS API 오류: {response_data.get('msg1')} (코드: {response_data.get('msg_cd')})")

            return response_data

        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"요청 실패: {str(e)}")

    def market_buy_order(self, symbol: str, qty: int) -> Dict:
        """[국내주식] 주식주문(현금) > 주식 시장가 매수 주문

        Args:
            symbol: 종목번호 (6자리)
            qty: 주문수량

        Returns:
            주문 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["cash_order"]
        tr_id = (base_info.TR_IDS["CASH_ORDER_PAPER"]["buy"] if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER"]["buy"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "PDNO": symbol,
            "ORD_DVSN": "01",  # 시장가
            "ORD_QTY": str(qty),
            "ORD_UNPR": "0",
        }

        result = self._request(endpoint, data, tr_id)
        print(f"시장가 매수 주문 완료: {symbol}, 수량: {qty}, 주문번호: {result.get('output', {}).get('ODNO')}")
        return result

    def market_sell_order(self, symbol: str, qty: int) -> Dict:
        """[국내주식] 주식주문(현금) > 주식 시장가 매도 주문

        Args:
            symbol: 종목번호 (6자리)
            qty: 주문수량

        Returns:
            주문 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["cash_order"]
        tr_id = (base_info.TR_IDS["CASH_ORDER_PAPER"]["sell"] if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER"]["sell"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "PDNO": symbol,
            "ORD_DVSN": "01",  # 시장가
            "ORD_QTY": str(qty),
            "ORD_UNPR": "0",
        }

        result = self._request(endpoint, data, tr_id)
        print(f"시장가 매도 주문 완료: {symbol}, 수량: {qty}, 주문번호: {result.get('output', {}).get('ODNO')}")
        return result

    def limit_buy_order(self, symbol: str, qty: int, price: int) -> Dict:
        """[국내주식] 주식주문(현금) > 주식 지정가 매수 주문

        Args:
            symbol: 종목번호 (6자리)
            qty: 주문수량
            price: 주문단가

        Returns:
            주문 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["cash_order"]
        tr_id = (base_info.TR_IDS["CASH_ORDER_PAPER"]["buy"] if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER"]["buy"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "PDNO": symbol,
            "ORD_DVSN": "00",  # 지정가
            "ORD_QTY": str(qty),
            "ORD_UNPR": str(price),
        }

        result = self._request(endpoint, data, tr_id)
        print(f"지정가 매수 주문 완료: {symbol}, 수량: {qty}, 가격: {price}, 주문번호: {result.get('output', {}).get('ODNO')}")
        return result

    def limit_sell_order(self, symbol: str, qty: int, price: int) -> Dict:
        """[국내주식] 주식주문(현금) > 주식 지정가 매도 주문

        Args:
            symbol: 종목번호 (6자리)
            qty: 주문수량
            price: 주문단가

        Returns:
            주문 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["cash_order"]
        tr_id = (base_info.TR_IDS["CASH_ORDER_PAPER"]["sell"] if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER"]["sell"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "PDNO": symbol,
            "ORD_DVSN": "00",  # 지정가
            "ORD_QTY": str(qty),
            "ORD_UNPR": str(price),
        }

        result = self._request(endpoint, data, tr_id)
        print(f"지정가 매도 주문 완료: {symbol}, 수량: {qty}, 가격: {price}, 주문번호: {result.get('output', {}).get('ODNO')}")
        return result

    def cancel_order(self, symbol: str, org_order_no: str, order_qty: int, order_type: str = "00") -> Dict:
        """[국내주식] 주식주문(정정취소) > 주식 주문 취소

        Args:
            symbol: 종목번호 (6자리)
            org_order_no: 원주문번호
            order_qty: 취소할 수량
            order_type: 주문구분 (00: 지정가, 01: 시장가)

        Returns:
            취소 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["modify_order"]
        tr_id = (base_info.TR_IDS.get("CASH_ORDER_MODIFY_PAPER") if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER_MODIFY"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "KRX_FWDG_ORD_ORGNO": "",  # 한국거래소전송주문조직번호 (공백)
            "ORGN_ODNO": org_order_no,  # 원주문번호
            "ORD_DVSN": order_type,  # 주문구분
            "RVSE_CNCL_DVSN_CD": "02",  # 정정취소구분코드 (01: 정정, 02: 취소)
            "ORD_QTY": "0",  # 취소시 0
            "ORD_UNPR": "0",  # 취소시 0
            "QTY_ALL_ORD_YN": "Y",  # 잔량전부주문여부 (Y: 잔량전부)
        }

        result = self._request(endpoint, data, tr_id)
        print(f"주문 취소 완료: 원주문번호: {org_order_no}")
        return result

    def modify_order(self, symbol: str, org_order_no: str, new_qty: int, new_price: int, order_type: str = "00") -> Dict:
        """[국내주식] 주식주문(정정취소) > 주식 주문 정정

        Args:
            symbol: 종목번호 (6자리)
            org_order_no: 원주문번호
            new_qty: 정정할 수량
            new_price: 정정할 가격
            order_type: 주문구분 (00: 지정가, 01: 시장가)

        Returns:
            정정 결과 딕셔너리
        """
        endpoint = base_info.ENDPOINTS["modify_order"]
        tr_id = (base_info.TR_IDS.get("CASH_ORDER_MODIFY_PAPER") if self.is_paper
                 else base_info.TR_IDS["CASH_ORDER_MODIFY"])

        data = {
            "CANO": self.account_no,
            "ACNT_PRDT_CD": self.account_prod_cd,
            "KRX_FWDG_ORD_ORGNO": "",  # 한국거래소전송주문조직번호 (공백)
            "ORGN_ODNO": org_order_no,  # 원주문번호
            "ORD_DVSN": order_type,  # 주문구분
            "RVSE_CNCL_DVSN_CD": "01",  # 정정취소구분코드 (01: 정정, 02: 취소)
            "ORD_QTY": str(new_qty),
            "ORD_UNPR": str(new_price),
            "QTY_ALL_ORD_YN": "N",
        }

        result = self._request(endpoint, data, tr_id)
        print(f"주문 정정 완료: 원주문번호: {org_order_no}, 수량: {new_qty}, 가격: {new_price}")
        return result


if __name__ == "__main__":
    # 테스트 코드 예시
    tm = TokenManager()
    client = KISPostClient(tm)
    print("KISPostClient 초기화 완료")
    print(f"계좌번호: {client.account_no}-{client.account_prod_cd}")

    # TODO: 실제 주문 테스트는 신중하게!
    # 예: result = client.limit_buy_order("005930", 1, 70000)
