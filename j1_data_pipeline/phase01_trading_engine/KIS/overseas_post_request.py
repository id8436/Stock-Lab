"""
KIS 해외주식 POST 요청 클라이언트.
국내주식 kis_post_request.py의 해외판.

※ KIS 해외주식은 '시장가' 주문 코드가 없습니다.
   "00" (지정가) 주문으로 현재가를 직접 전달하는 방식을 사용합니다.
"""
from j0_config.step01_import_secret_info import requests


import json
from typing import Dict

from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import overseas_base_info as ovrs_info


class KISOverseasPostClient:
    """KIS 해외주식 POST 요청 클라이언트 (실전 미국 주식 기준)

    ⚠️ 모의투자(paper) TR_ID는 아직 KIS 공식 문서로 검증되지 않았습니다.
    is_paper=True 상태에서 주문 메서드를 호출하면 NotImplementedError로 명시적으로 차단합니다.
    """

    def __init__(self, token_mgr: TokenManager):
        self.token_mgr = token_mgr
        self.app_key = token_mgr.app_key
        self.app_secret = token_mgr.app_secret
        self.account_no = token_mgr.account_no
        self.account_prod_cd = token_mgr.account_prod_cd
        self.is_paper = getattr(token_mgr, 'is_paper', False)

    def _guard_paper_order(self) -> None:
        """해외주식 모의투자 TR_ID 미검증 상태에서 주문 실행을 막는다."""
        if self.is_paper:
            raise NotImplementedError(
                "해외주식 모의투자 TR_ID가 아직 검증되지 않아 주문 기능을 차단합니다. "
                "KIS 개발자센터에서 모의투자 TR_ID 확인 후 overseas_base_info.py에 추가하세요."
            )

    def _request(self, endpoint_key: str, data: Dict = None,
                 tr_id: str = None, timeout: int = 10) -> Dict:
        token = self.token_mgr.get_access_token()
        url = f"{self.token_mgr.base_url}{ovrs_info.ENDPOINTS[endpoint_key]}"
        headers = {
            "authorization": f"Bearer {token}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "content-type": "application/json; charset=utf-8",
        }
        if tr_id:
            headers["tr_id"] = tr_id
        resp = requests.post(url, headers=headers, data=json.dumps(data or {}), timeout=timeout)
        resp.raise_for_status()
        resp_data = resp.json()
        if resp_data.get("rt_cd") != "0":
            raise RuntimeError(f"KIS 해외 주문 API 오류: {resp_data.get('msg1')} ({resp_data.get('msg_cd')})")
        return resp_data

    # ── 매수 ────────────────────────────────────────────────────────────

    def limit_buy_order(self, symbol: str, qty: int, price: float,
                        order_excd: str = "NASD") -> Dict:
        """해외주식 지정가 매수 주문.

        Args:
            symbol    : 종목 심볼 (AAPL 등)
            qty       : 주문 수량
            price     : 주문 가격 (USD 등 현지 통화)
            order_excd: 주문용 거래소 코드 (NASD / NYSE / AMEX)
        """
        self._guard_paper_order()
        tr_id = ovrs_info.TR_IDS["OVRS_ORDER_BUY"]
        body = {
            "CANO":          self.account_no,
            "ACNT_PRDT_CD":  self.account_prod_cd,
            "OVRS_EXCG_CD":  order_excd,
            "PDNO":          symbol,
            "ORD_DVSN":      "00",          # 지정가
            "ORD_QTY":       str(qty),
            "OVRS_ORD_UNPR": str(price),
            "ORD_SVR_DVSN_CD": "0",
        }
        result = self._request("order", body, tr_id)
        order_no = result.get("output", {}).get("ODNO", "")
        print(f"[해외] 지정가 매수 주문: {symbol} {qty}주 @ {price}  주문번호: {order_no}")
        return result

    def market_buy_order(self, symbol: str, qty: int, price: float,
                         order_excd: str = "NASD") -> Dict:
        """해외주식 시장가 매수 (지정가 주문으로 근사).

        KIS 해외주식은 LOO/MOO 등 특수 주문이 별도 존재하지만,
        단순 구현에서는 현재가를 그대로 전달하는 지정가로 처리합니다.
        """
        return self.limit_buy_order(symbol=symbol, qty=qty, price=price,
                                    order_excd=order_excd)

    # ── 매도 ────────────────────────────────────────────────────────────

    def limit_sell_order(self, symbol: str, qty: int, price: float,
                         order_excd: str = "NASD") -> Dict:
        """해외주식 지정가 매도 주문."""
        self._guard_paper_order()
        tr_id = ovrs_info.TR_IDS["OVRS_ORDER_SELL"]
        body = {
            "CANO":          self.account_no,
            "ACNT_PRDT_CD":  self.account_prod_cd,
            "OVRS_EXCG_CD":  order_excd,
            "PDNO":          symbol,
            "ORD_DVSN":      "00",
            "ORD_QTY":       str(qty),
            "OVRS_ORD_UNPR": str(price),
            "ORD_SVR_DVSN_CD": "0",
        }
        result = self._request("order", body, tr_id)
        order_no = result.get("output", {}).get("ODNO", "")
        print(f"[해외] 지정가 매도 주문: {symbol} {qty}주 @ {price}  주문번호: {order_no}")
        return result

    def market_sell_order(self, symbol: str, qty: int, price: float,
                          order_excd: str = "NASD") -> Dict:
        """해외주식 시장가 매도 (지정가 근사)."""
        return self.limit_sell_order(symbol=symbol, qty=qty, price=price,
                                     order_excd=order_excd)

    # ── 취소 ────────────────────────────────────────────────────────────

    def cancel_order(self, symbol: str, org_order_no: str, order_qty: int,
                     order_excd: str = "NASD") -> Dict:
        """해외주식 주문 취소."""
        self._guard_paper_order()
        tr_id = ovrs_info.TR_IDS["OVRS_ORDER_MODIFY"]
        body = {
            "CANO":             self.account_no,
            "ACNT_PRDT_CD":     self.account_prod_cd,
            "OVRS_EXCG_CD":     order_excd,
            "PDNO":             symbol,
            "ORGN_ODNO":        org_order_no,
            "RVSE_CNCL_DVSN_CD": "02",      # 취소
            "ORD_QTY":          str(order_qty),
            "OVRS_ORD_UNPR":    "0",
            "QTY_ALL_ORD_YN":   "Y",
        }
        result = self._request("order_modify", body, tr_id)
        print(f"[해외] 주문 취소 완료: {symbol}  원주문번호: {org_order_no}")
        return result

