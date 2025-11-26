## 세금 수수료 등은 자동 계산되니, test 머신에 직접 담는 건??
# 세금, 수수료 등 각종 기초 정보들을 담는다.
from dataclasses import dataclass
from datetime import time

# data_machine에서 참고하는 값.
commission_rate = 0.0025  # 0.25%? 세금과 수수료. 러프하게 잡아봄.
fixed_commission = 1000  # 고정수수료 1000원?


@dataclass
class MarketHours:
    """시장별 거래 시간 정보"""
    name: str
    open_time: time
    close_time: time
    timezone_note: str = "KST"  # 한국 시간 기준

    def is_cross_day(self) -> bool:
        """장 마감이 다음날로 넘어가는지 여부"""
        return self.close_time < self.open_time


# 시장별 거래 시간 정보 (한국시간 기준)
MARKET_INFOS = {
    "KOSPI": MarketHours(  # 한국거래소
        name="코스피(KOSPI)",
        open_time=time(9, 0, 0),
        close_time=time(15, 30, 0),
    ),
    "KOSDAQ": MarketHours(  # 한국거래소
        name="코스닥(KOSDAQ)",
        open_time=time(9, 0, 0),
        close_time=time(15, 30, 0),
    ),
    "NASDAQ": MarketHours(
        name="나스닥(NASDAQ)",
        open_time=time(23, 30, 0),  # 서머타임: 22:30, 동절기: 23:30
        close_time=time(6, 0, 0),   # 다음날
        timezone_note="KST (서머타임/동절기 주의)",
    ),
    "NYSE": MarketHours(
        name="뉴욕증권거래소(NYSE)",
        open_time=time(23, 30, 0),
        close_time=time(6, 0, 0),
        timezone_note="KST (서머타임/동절기 주의)",
    ),
    "XETRA": MarketHours(  # 프랑크푸르트 전자거래소
        name="독일거래소(XETRA)",
        open_time=time(16, 30, 0),
        close_time=time(1, 0, 0),  # 다음날
    ),
    "LSE": MarketHours(  # London Stock Exchange
        name="런던증권거래소(LSE)",
        open_time=time(17, 0, 0),
        close_time=time(1, 30, 0),  # 다음날
    ),
    "TSE": MarketHours(  # Tokyo Stock Exchange
        name="도쿄증권거래소(TSE)",
        open_time=time(9, 0, 0),
        close_time=time(15, 0, 0),
    ),
    "HKEX": MarketHours(  # Hong Kong Exchanges
        name="홍콩거래소(HKEX)",
        open_time=time(10, 30, 0),
        close_time=time(17, 0, 0),
        timezone_note="KST (점심시간 13:00-14:00)",
    ),
}
# 사용 예시:
# from j1_data_pipeline.step01_get_origin_data.market_info import MARKET_HOURS
# kr_market = MARKET_INFOS["KR"]
# print(f"{kr_market.name} 시장: {kr_market.open_time} ~ {kr_market.close_time}")
