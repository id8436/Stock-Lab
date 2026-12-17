"""
KIS 해외주식 GET 요청 클라이언트.
국내주식 kis_get_request.py의 해외판.
"""
from j0_config.step01_import_secret_info import requests


from typing import Dict
import pandas as pd

from j1_data_pipeline.phase01_trading_engine.KIS.auth_manager import TokenManager
from j1_data_pipeline.phase01_trading_engine.KIS import overseas_base_info as ovrs_info


class KISOverseasGetClient:
    """KIS 해외주식 GET 요청 클라이언트"""

    def __init__(self, token_mgr: TokenManager):
        self.token_mgr = token_mgr
        self.app_key = token_mgr.app_key
        self.app_secret = token_mgr.app_secret
        self.account_no = token_mgr.account_no
        self.account_prod_cd = token_mgr.account_prod_cd
        self._last_keyb = ""

    def _request(self, endpoint_key: str, params: Dict = None,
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
        resp = requests.get(url, headers=headers, params=params or {}, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if data.get("rt_cd") != "0":
            raise RuntimeError(f"KIS 해외 API 오류: {data.get('msg1')} ({data.get('msg_cd')})")
        return data

    # ── 현재가 ──────────────────────────────────────────────────────────

    def get_price(self, symbol: str, excd: str) -> Dict:
        """해외주식 현재가 조회.
        반환 output 주요 키: last(현재가), open, high, low, tvol(거래량), rate(등락률)
        """
        data = self._request(
            "ovrs_price",
            {"AUTH": "", "EXCD": excd, "SYMB": symbol},
            ovrs_info.TR_IDS["OVRS_PRICE"],
        )
        output = data.get("output", {})
        print(f"[해외] {symbol}({excd}) 현재가: {output.get('last','?')} ({output.get('rate','?')}%)")
        return output

    def get_asking_price(self, symbol: str, excd: str) -> Dict:
        """해외주식 호가 조회."""
        data = self._request(
            "ovrs_asking_price",
            {"AUTH": "", "EXCD": excd, "SYMB": symbol},
            ovrs_info.TR_IDS["OVRS_ASKING_PRICE"],
        )
        return data.get("output", {})

    # ── 분봉 ────────────────────────────────────────────────────────────

    def get_minute_candles(self, symbol: str, excd: str, nmin: int = 1,
                           nrec: int = 120, keyb: str = "") -> pd.DataFrame:
        """해외주식 분봉 1회 조회 (최대 120개).

        Args:
            symbol: 종목 심볼 (AAPL 등)
            excd  : 거래소 코드 (NAS / NYS / AMS)
            nmin  : 분 단위 (1, 2, 3, 5, 10, 15, 30, 60)
            nrec  : 요청 레코드 수 (최대 120)
            keyb  : 페이징 버퍼 키 (연속 조회 시 이전 output1.keyb 값)
        """
        data = self._request(
            "ovrs_time_chart",
            {
                "AUTH": "", "EXCD": excd, "SYMB": symbol,
                "NMIN": str(nmin), "PINC": "1",
                "NEXT": "", "NREC": str(min(nrec, 120)),
                "FILL": "Y", "KEYB": keyb,
            },
            ovrs_info.TR_IDS["OVRS_TIME_CHART"],
        )
        candles = data.get("output2", [])
        self._last_keyb = data.get("output1", {}).get("keyb", "")

        if not candles:
            return pd.DataFrame()

        raw = pd.DataFrame(candles)
        vol_col = "tvol" if "tvol" in raw.columns else ("evol" if "evol" in raw.columns else None)
        df = pd.DataFrame({
            "Time":   raw["kymd"].astype(str) + raw["khms"].astype(str).str.zfill(6),
            "Open":   pd.to_numeric(raw["open"],  errors="coerce"),
            "High":   pd.to_numeric(raw["high"],  errors="coerce"),
            "Low":    pd.to_numeric(raw["low"],   errors="coerce"),
            "Close":  pd.to_numeric(raw["last"],  errors="coerce"),
            "Volume": pd.to_numeric(raw[vol_col], errors="coerce") if vol_col else 0,
        })
        df["Time"] = pd.to_datetime(df["Time"], format="%Y%m%d%H%M%S")
        df.set_index("Time", inplace=True)
        return df.sort_index()

    def get_available_window(self, symbol: str, excd: str, nmin: int = 1) -> Dict:
        """현재 API가 제공하는 분봉 시간 범위(1페이지 기준) 탐지.

        Returns:
            {
                'start': pd.Timestamp | None,
                'end': pd.Timestamp | None,
                'has_older_page': bool,   # KEYB 존재 여부
                'rows': int,
            }
        """
        df = self.get_minute_candles(symbol=symbol, excd=excd, nmin=nmin, nrec=120, keyb="")
        return {
            'start': df.index.min() if not df.empty else None,
            'end': df.index.max() if not df.empty else None,
            'has_older_page': bool(self._last_keyb),
            'rows': len(df),
        }

    def get_minute_candles_range(self, symbol: str, excd: str,
                                 from_date: str, to_date: str = None,
                                 nmin: int = 1) -> pd.DataFrame:
        """여러 페이지를 합산하여 from_date 이후 분봉 전체를 반환.
        국내 KISBroker.get_minute_candles()와 동일한 호출 패턴.
        """
        all_df = pd.DataFrame()
        keyb = ""
        for _ in range(50):  # 안전 상한 (50 × 120 = 6,000개)
            page = self.get_minute_candles(symbol=symbol, excd=excd,
                                           nmin=nmin, keyb=keyb)
            if page.empty:
                break
            all_df = pd.concat([all_df, page])
            all_df = all_df[~all_df.index.duplicated(keep="last")]
            if from_date and page.index[0] < pd.Timestamp(from_date):
                all_df = all_df[all_df.index >= pd.Timestamp(from_date)]
                break
            keyb = self._last_keyb
            if not keyb:
                break

        if all_df.empty:
            return all_df

        # 날짜 필터 전 범위(진단용)
        raw_start, raw_end = all_df.index.min(), all_df.index.max()

        if to_date:
            all_df = all_df[all_df.index <= pd.Timestamp(to_date)]

        if from_date:
            all_df = all_df[all_df.index >= pd.Timestamp(from_date)]

        # 해외 API가 과거 데이터를 충분히 주지 못하는 경우를 명확히 로그로 남긴다.
        if all_df.empty:
            print(
                f"[해외] {symbol}({excd}) 요청 구간 {from_date} ~ {to_date} 에 해당하는 분봉이 없습니다. "
                f"(API 수신 범위: {raw_start} ~ {raw_end})"
            )
        elif from_date and pd.Timestamp(from_date) < raw_start:
            print(
                f"[해외] {symbol}({excd}) 요청 시작 {from_date} 이 API 하한({raw_start})보다 과거입니다. "
                f"하한 이전 구간은 KIS 해외 분봉 API에서 제공되지 않아 잘려서 수집됩니다."
            )

        return all_df.sort_index()

    # ── 잔고 ────────────────────────────────────────────────────────────

    def get_balance(self, order_excd: str = "NASD") -> Dict:
        """해외주식 잔고 조회.
        Args:
            order_excd: 주문용 거래소 코드 (NASD / NYSE / AMEX / SEHK 등)
        """
        tr_id = (ovrs_info.TR_IDS["INQUIRE_BALANCE_US"]
                 if order_excd in {"NASD", "NYSE", "AMEX"}
                 else ovrs_info.TR_IDS["INQUIRE_BALANCE_OTHER"])
        currency = "USD" if order_excd in {"NASD", "NYSE", "AMEX"} else ""
        data = self._request(
            "inquire_balance",
            {
                "CANO": self.account_no, "ACNT_PRDT_CD": self.account_prod_cd,
                "OVRS_EXCG_CD": order_excd, "TR_CRCY_CD": currency,
                "CTX_AREA_FK200": "", "CTX_AREA_NK200": "",
            },
            tr_id,
        )
        holdings = data.get("output1", [])
        raw_summary = data.get("output2")
        if isinstance(raw_summary, list):
            summary = raw_summary[0] if raw_summary and isinstance(raw_summary[0], dict) else {}
        elif isinstance(raw_summary, dict):
            summary = raw_summary
        else:
            summary = {}
        print(f"[해외] 보유종목 {len(holdings)}개 조회 완료")
        return {"holdings": holdings, "summary": summary}

    def get_inquire_psamount(self, symbol: str, order_excd: str, price: float = 0) -> Dict:
        """해외주식 매수가능금액 조회."""
        data = self._request(
            "inquire_psamount",
            {
                "CANO": self.account_no, "ACNT_PRDT_CD": self.account_prod_cd,
                "OVRS_EXCG_CD": order_excd, "OVRS_ORD_UNPR": str(price),
                "ITEM_CD": symbol,
            },
            ovrs_info.TR_IDS["INQUIRE_PSAMOUNT"],
        )
        return data.get("output", {})

