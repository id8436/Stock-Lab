"""Bithumb API 2.1.0 메인 클라이언트"""
from typing import Dict, Any, Optional
import pandas as pd
from datetime import datetime
from j0_personal_setting import secret
from j1_data_pipeline.step00_trading_engine.base_client_frame import BrokerBase
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.auth_manager import AuthManager
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.bithumb_get_request import BithumbGetClient
from j1_data_pipeline.step00_trading_engine.bithumb.api2_1_0.bithumb_post_request import BithumbPostClient


class BithumbBroker(BrokerBase):
    """"""
    commission_rate = 0.0025  # 수수료(비율)
    flat_fee = 0  # 수수료(고정)
    minimum_fee = 0  # 수수료(최소)
    # 주문 단위 규칙
    # 빗썸의 경우 https://www.bithumb.com/customer_support/info_guide/info-guide/536 에 있음.
    minimum_order = 0  # 최소 주문금액
    price_unit_rules = {  # 금액 단위 (소수점 자릿수)
        (0, float('inf')): 0,
    }
    coin_unit_rules = {  # 수량 단위 (소수점 자릿수)
        (0, 100): 0,
        (100, 1000): 4,
        (1000, 10000): 4,
        (10000, 100000): 8,
        (100000, 1000000): 8,
        (1000000, float('inf')): 8,
    }
    def __init__(self,
                 api_key: str = secret.bithumb_api_key,
                 api_secret: str = secret.bithumb_api_secret):
        """
        Args:
            api_key: Bithumb API Key (기본값: secret.bithumb_api_key)
            api_secret: Bithumb API Secret (기본값: secret.bithumb_api_secret)
        """
        self.api_key = api_key
        self.api_secret = api_secret

        # 인증 관리자 초기화
        self.auth_manager = AuthManager(api_key=self.api_key, api_secret=self.api_secret)

        # GET/POST 클라이언트 초기화
        self.get_client = BithumbGetClient(self.auth_manager)
        self.post_client = BithumbPostClient(self.auth_manager)

        # 연결 테스트
        self.is_connected = self.connect()

    # ========== 필수 공통 메서드 (BrokerBase 상속) ==========

    def connect(self) -> bool:
        """API 연결 테스트

        Returns:
            bool: 연결 성공 여부
        """
        try:
            # Public API로 연결 테스트 (현재가 조회)
            result = self.get_client.get_ticker("BTC", "KRW")
            if result.get('status') == '0000':
                print("✅ Bithumb API 연결 성공")
                return True
            else:
                print("❌ Bithumb API 연결 실패")
                return False
        except Exception as e:
            print(f"❌ Bithumb API 연결 실패: {e}")
            return False

    def get_balance(self) -> pd.DataFrame:
        """계좌 잔고 조회 (DataFrame 반환)

        Returns:
            DataFrame: 보유 코인 및 원화 잔고
        """
        try:
            result = self.get_client.get_balance("ALL")
            data = result.get('data', {})

            # 보유 코인 목록 생성
            holdings = []
            total_krw = float(data.get('total_krw', 0))
            available_krw = float(data.get('available_krw', 0))

            # 원화 정보 추가
            holdings.append({
                "통화": "KRW",
                "보유수량": total_krw,
                "사용가능": available_krw,
                "거래중": total_krw - available_krw,
                "평가금액(KRW)": total_krw
            })

            # 각 코인별 잔고 확인
            for key, value in data.items():
                if key.startswith('total_') and key != 'total_krw':
                    currency = key.replace('total_', '').upper()
                    total = float(value)

                    if total > 0:  # 보유량이 있는 경우만
                        available = float(data.get(f'available_{currency.lower()}', 0))
                        in_use = float(data.get(f'in_use_{currency.lower()}', 0))

                        # 현재가 조회
                        try:
                            ticker = self.get_client.get_ticker(currency, "KRW")
                            current_price = float(ticker.get('data', {}).get('closing_price', 0))
                            value_krw = total * current_price
                        except:
                            current_price = 0
                            value_krw = 0

                        holdings.append({
                            "통화": currency,
                            "보유수량": total,
                            "사용가능": available,
                            "거래중": in_use,
                            "현재가": current_price,
                            "평가금액(KRW)": value_krw
                        })

            # DataFrame 생성
            df = pd.DataFrame(holdings)

            if df.empty:
                print("보유 자산 없음")
                return pd.DataFrame()

            # 총 평가금액 계산
            total_value = df['평가금액(KRW)'].sum()

            print(f"\n{'=' * 80}")
            print(f"💰 총평가금액: {total_value:>15,.0f}원")
            print(f"{'=' * 80}\n")

            return df

        except Exception as e:
            print(f"잔고 조회 실패: {e}")
            return pd.DataFrame()

    def market_buy(self, ticker: str, units: float) -> Dict[str, Any]:
        """시장가 매수 주문

        Args:
            ticker: 통화 코드 (BTC, ETH 등)
            units: 매수할 금액 (KRW)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.market_buy_order(ticker, units)
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "units": units,
                "type": "market_buy",
                "message": result.get('message', '매수 주문 성공')
            }
        except Exception as e:
            print(f"시장가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def market_sell(self, ticker: str, units: float) -> Dict[str, Any]:
        """시장가 매도 주문

        Args:
            ticker: 통화 코드
            units: 매도할 수량 (코인 개수)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.market_sell_order(ticker, units)
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "units": units,
                "type": "market_sell",
                "message": result.get('message', '매도 주문 성공')
            }
        except Exception as e:
            print(f"시장가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_buy(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매수 주문

        Args:
            ticker: 통화 코드
            qty: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.limit_buy_order(ticker, qty, int(price))
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "price": price,
                "qty": qty,
                "type": "limit_buy"
            }
        except Exception as e:
            print(f"지정가 매수 실패: {e}")
            return {"success": False, "error": str(e)}

    def limit_sell(self, ticker: str, qty: float, price: float) -> Dict[str, Any]:
        """지정가 매도 주문

        Args:
            ticker: 통화 코드
            qty: 주문 수량
            price: 주문 가격 (KRW)

        Returns:
            dict: 주문 결과
        """
        try:
            result = self.post_client.limit_sell_order(ticker, qty, int(price))
            return {
                "success": True,
                "order_id": result.get('order_id'),
                "ticker": ticker,
                "price": price,
                "qty": qty,
                "type": "limit_sell"
            }
        except Exception as e:
            print(f"지정가 매도 실패: {e}")
            return {"success": False, "error": str(e)}

    def cancel_order(self, order_id: str) -> bool:
        """주문 취소

        Args:
            order_id: 주문 ID

        Returns:
            bool: 취소 성공 여부
        """
        # Bithumb은 취소 시 ticker와 order_type이 필요하지만,
        # BrokerBase 인터페이스에서는 order_id만 받으므로
        # order_id에 정보를 포함시키거나 별도 저장이 필요
        # 여기서는 order_id를 "ticker:type:id" 형식으로 가정
        try:
            parts = order_id.split(':')
            if len(parts) == 3:
                ticker, order_type, actual_id = parts
            else:
                # 형식이 맞지 않으면 실패
                print(f"주문 취소 실패: order_id는 'ticker:type:id' 형식이어야 합니다")
                return False

            result = self.post_client.cancel_order(actual_id, ticker, order_type)
            return result.get('success', False)
        except Exception as e:
            print(f"주문 취소 실패: {e}")
            return False

    # ========== BrokerBase 필수 메서드 ==========

    def get_minute_candles(self, ticker: str, timeframe: str = "1m", count: int = 200,
                           from_date: str = None,  # "2025-09-19 20:48:00" 형태. from_date 이전 데이터는 제외
                           to_date: str = None,    # "2025-10-15 20:48:00" 형태. 조회 종료 시점
                           payment_currency: str = "KRW",
                           **kwargs  # 추가 키워드 인자 무시 (하위 호환성)
                           ) -> pd.DataFrame:
        """캔들 데이터 조회 (분봉) - BrokerBase 인터페이스

        Bithumb API는 한 번에 최대 200개 캔들만 제공하므로,
        필요시 여러 번 호출하여 데이터를 합칩니다.
        목적 시간(to_date)으로부터 과거로 거슬러올라가며 데이터 수집.

        Args:
            ticker: 통화 코드 (BTC, ETH 등)
            timeframe: 시간 프레임 (1m, 3m, 5m, 10m, 15m, 30m, 60m, 240m)
            count: 가져올 캔들 개수
            from_date: 조회 시작 날짜 (YYYY-MM-DD HH:mm:ss, 이 시간 이전 데이터는 제외)
            to_date: 조회 종료 시점 (YYYY-MM-DD HH:mm:ss, 기본값: 현재)
            payment_currency: 결제 통화 (기본값: KRW, Bithumb 전용)
            **kwargs: 추가 인자 무시

        Returns:
            DataFrame: 캔들스틱 데이터 (인덱스: time, 컬럼: open, high, low, close, volume)
        """
        # timeframe을 unit으로 변환 (1m -> 1, 60m -> 60)
        unit = int(timeframe.replace('m', ''))

        # to_date 설정
        to = to_date  # None이면 최신 데이터부터

        # from_date를 datetime으로 변환 (비교용)
        if from_date is not None:
            count = float('inf')

        all_candles = pd.DataFrame()

        # Bithumb API는 한 번에 최대 200개만 제공
        while len(all_candles) < count:
            # 캔들 데이터 조회
            df = self.get_client.get_minute_candlestick(
                currency=ticker,
                payment_currency=payment_currency,
                unit=unit,
                to=to,
                count=min(200, int(count) if count != float('inf') else 200)
            )
            # 데이터가 없으면 종료
            if df.empty:
                print("⚠️ 더 이상 조회할 데이터가 없습니다.")
                break

            # from_date가 지정된 경우, 해당 날짜 이전 데이터 필터링
            if from_date is not None:
                oldest_date = df.index[0].strftime("%Y-%m-%d %H:%M:%S")
                if oldest_date < from_date:
                    # from_date 이후의 데이터만 남기고 종료
                    df = df[df.index >= pd.to_datetime(from_date)]
                    all_candles = pd.concat([df, all_candles])
                    break

            # 데이터 합치기
            all_candles = pd.concat([df, all_candles])

            # 중복 인덱스 제거
            all_candles = all_candles[~all_candles.index.duplicated(keep='last')]

            # 200개 미만이면 더 이상 과거 데이터 없음
            if len(df) < 200:
                print("⚠️ 모든 데이터를 조회했습니다.")
                break

            # 다음 조회를 위해 to를 가장 오래된 시간으로 설정
            to = df.index[0].strftime("%Y-%m-%d %H:%M:%S")

            # 목표 개수 도달 시 종료
            if len(all_candles) >= count:
                break

        # 최종 정렬 및 개수 맞추기
        all_candles = all_candles.sort_index(ascending=True)

        # count가 무한대가 아니면 개수 제한
        if count != float('inf'):
            all_candles = all_candles.tail(int(count))

        return all_candles

    # ========== 추가 조회 메서드 ==========

    def get_ticker(self, ticker: str = "BTC") -> Dict[str, Any]:
        """현재가 정보 조회

        Args:
            ticker: 통화 코드

        Returns:
            dict: 현재가 정보
        """
        return self.get_client.get_ticker(ticker, "KRW")

    def get_orderbook(self, ticker: str = "BTC") -> Dict[str, Any]:
        """호가 정보 조회

        Args:
            ticker: 통화 코드

        Returns:
            dict: 호가 정보
        """
        return self.get_client.get_orderbook(ticker, "KRW")


    def get_orders(self, ticker: str = "BTC", order_type: str = "bid") -> Dict[str, Any]:
        """미체결 주문 조회

        Args:
            ticker: 통화 코드
            order_type: 주문 타입 (bid/ask)

        Returns:
            dict: 미체결 주문 목록
        """
        return self.get_client.get_orders(ticker, order_type)


# 테스트 코드
if __name__ == "__main__":
    print("=" * 80)
    print("Bithumb API 2.1.0 클라이언트 테스트")
    print("=" * 80)

    # 클라이언트 초기화
    client = BithumbBroker()

    if not client.is_connected:
        print("❌ API 연결 실패. 테스트를 종료합니다.")
        exit(1)

    # 현재가 조회 테스트
    print("\n[1] 현재가 조회 (BTC)")
    try:
        ticker = client.get_ticker("BTC")
        data = ticker.get('data', {})
        print(f"  현재가: {float(data.get('closing_price', 0)):,.0f}원")
        print(f"  24시간 거래량: {float(data.get('units_traded_24H', 0)):,.4f}BTC")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    # 캔들스틱 조회 테스트
    print("\n[2] 1분봉 캔들스틱 조회 (KRW-BTC)")
    try:
        df = client.get_minute_candles(
            ticker="BTC",
            payment_currency="KRW",
            timeframe='1m',
            count=100,
            from_date="2025-10-01 00:01:00",
            to_date="2025-10-01 00:04:00"
        )
        if not df.empty:
            print(df.head())
            print(f"  총 {len(df)}개 캔들 조회 완료")
        else:
            print("  ⚠️ 데이터 없음")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    # 잔고 조회 테스트 (Private API)
    print("\n[3] 잔고 조회")
    try:
        balance_df = client.get_balance()
        if not balance_df.empty:
            print(balance_df.to_string(index=False))
        else:
            print("  ⚠️ 잔고 없음")
    except Exception as e:
        print(f"  ❌ 실패: {e}")

    print("\n" + "=" * 80)
