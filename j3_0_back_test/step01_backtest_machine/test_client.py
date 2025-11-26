import datetime
import math
from j3_1_back_test_personal_setting.back_testing_config import broker_match

import j1_data_pipeline.step00_trading_engine.bithumb.machine as Trade_machine  # 크립토 갯수 맞추기용.
Machine = Trade_machine.Machine()


class Test_client():
    def __init__(self, market, assets):
        self.market = market
        self.assets = assets  # 외부에서 온 자산을 변형시킨다.
        # 머신 매칭.
        self.broker = broker_match(market=market)

    def test_buy(self, ticker, qty, price, payment_currency="krw"):
        '''테스트로 샀을 때의 과정.
        사고 팔 때는 수량, 가격 조정해서 진행함.'''
        '''
        assets : 자산을 기록하는 사전.
        price : 1qty 당 가격
        '''
        # normalize_order 제거 - 이미 백테스팅 엔진에서 정규화된 값을 받음
        total_price = price * qty
        total_price = math.ceil(total_price * (1 + self.broker.commission_rate))
        # 사기 전 점검.
        if total_price > self.assets[payment_currency]:
            print(f'테스트 못삼.{datetime.datetime.now()}. {ticker}을 {qty}만큼 {price}값에 살 돈이 모자람.')
            return None
        self.assets[ticker] = self.assets.get(ticker, 0) + qty
        self.assets[payment_currency] -= total_price
        print(f'테스트 삼.{ticker}을 {datetime.datetime.now()}에. {ticker}을 {qty}만큼 {price}값에 {payment_currency} 총 {total_price}만큼 소모. 현재 {payment_currency}: {self.assets[payment_currency]}')
        return True

    def test_sell(self, ticker, qty, price, payment_currency="krw"):
        '''테스트로 팔 때의 과정.
        주의: qty와 price는 이미 normalize_order()로 정규화된 값이어야 함!'''
        # normalize_order 제거 - 이미 백테스팅 엔진에서 정규화된 값을 받음
        total_price = price * qty
        total_price = math.floor(total_price * (1 - self.broker.commission_rate))
        self.assets[ticker] -= qty
        self.assets[payment_currency] += total_price
        print(f'테스트 팖.{datetime.datetime.now()}. {ticker}을 {qty}만큼 {price}값에 {payment_currency} 총 {total_price}만큼 팖. 현재 {payment_currency}: {self.assets[payment_currency]}')


if __name__ == "__main__":
    assets = {}
    assets['krw'] = 1000000
    test_machine = Test_client(market='CRYPTO', assets=assets)
    test_machine.test_buy(ticker="BTC", unit=0.00001203, price=10203001030, payment_currency="krw")

    # 제대로 수수료 등 테스트를 해보려면 실제 주문과 판매를 진행해보아야 할듯.