"""
DB에 저장된 분봉 데이터를 사용한 백테스팅 엔진

batch사이즈만큼 데이터 모아서 전략 진행.
ticker(key)에 대한 버퍼 수를 일정하게 유지하며(오래된 것 지우고 새로운 것 추가) 전략 진행.

주요 기능:
1. DB에서 모든 종목의 분봉 데이터를 미리 로드 (메모리에 올림)
2. 시간순으로 정렬하여 실제 매매 환경과 동일하게 처리
3. 전략 로직 적용 (매수/매도 시그널 생성)
4. 가상 거래 시뮬레이션
5. 최종 수익률 계산
"""

import math
import pandas as pd
from decimal import Decimal

from collections import defaultdict
from j3_1_back_test_personal_setting import back_testing_config
# DB 관리
from j3_0_back_test.step03_back_tasting.db_manager import DBManager

# 테스트 거래 머신
from j3_0_back_test.step01_backtest_machine.test_client import Test_client
from j3_1_back_test_personal_setting.back_testing_config import broker_match


class BacktestEngine:
    """DB 기반 시간순 백테스팅 엔진"""

    def __init__(self, params=back_testing_config.test_params,
                 data_preprocesser=back_testing_config.data_preprocesser, strategy_logic=back_testing_config.strategy_logic,
                 initial_krw=back_testing_config.initial_krw,
                 start_time=back_testing_config.start_time, end_time=back_testing_config.end_time):
        """
        Args:
            params: 전략 파라미터 딕셔너리
            data_preprocesser: 데이터 전처리 함수
            strategy_logic: 전략 로직 함수
            initial_krw: 초기 자산 (KRW)
            start_time: 백테스트 시작 시간 (str, 'YYYY-MM-DD HH:MM:SS')
            end_time: 백테스트 종료 시간 (str, 'YYYY-MM-DD HH:MM:SS')
        """
        self.params = params
        self.batch = params['param1']  # 데이터 윈도우 크기
        self.start_time = start_time
        self.end_time = end_time

        # 전략 선택
        self.data_preprocesser = data_preprocesser
        self.strategy_logic = strategy_logic

        # 자산 초기화
        self.initial_krw = initial_krw
        self.assets = {'krw': initial_krw}

        # DB 관리자 초기화
        self.db_manager = DBManager()

        # 시장별 테스트 머신 (lazy initialization)
        self.test_machines = {}

        # 종목별 과거 데이터 버퍼 (시간순 처리용)
        self.data_buffers = {}  # {ticker: deque of recent candles}

        # 매도 대기 주문 (종목별)
        self.sell_orders = defaultdict(dict)  # {ticker: {target_price: quantity}}

    def run_backtest(self, target_markets=None):
        """
        시간순 백테스팅 실행

        Args:
            target_markets: 테스트할 시장 리스트 (None이면 전체)
                예: ['CRYPTO', 'KOSPI', 'NASDAQ']
        """
        print(f"📅 기간: {self.start_time} ~ {self.end_time}")
        print(f"💰 초기 자산: {self.initial_krw:,} KRW")
        print(f"📊 파라미터: {self.params}")

        # 1. 모든 데이터를 미리 로드(df들과 테스트 머신)
        print("📥 데이터 로딩 중...")
        all_data = self._load_all_data()

        print(f"✅ 총 {len(all_data)}개 종목 데이터 로드 완료")

        # 2. 시간순으로 데이터 병합
        print("\n🔄 데이터 병합 및 정렬 중...")
        merged_timeline = self._create_merged_timeline(all_data)

        print(f"✅ 타임라인 생성 완료: {len(merged_timeline):,}개 시점")
        print(f"   시작: {merged_timeline[0]}")
        print(f"   종료: {merged_timeline[-1]}")
        # 3. 시간순으로 백테스팅 실행
        print("\n" + "="*80)
        print("🎯 백테스팅 실행 중...")
        print("="*80 + "\n")

        self._run_chronological_backtest(merged_timeline, all_data)

        # 4. 남은 자산 청산
        self._liquidate_all_remaining(all_data)

        # 5. 최종 결과 출력
        self._print_final_result()

    def _load_all_data(self):
        """모든 종목의 데이터를 메모리에 로드"""
        from j3_1_back_test_personal_setting.interest_ticker import tickers_block

        all_data = {}
        # interest_ticker에 정의된 종목만 로드
        for market, ticker_list in tickers_block.items():
            if market not in self.test_machines:
                self.test_machines[market] = Test_client(
                    market=market,
                    assets=self.assets
                )

            print(f"📂 [{market}] 시장 데이터 로딩 중...")
            for ticker in ticker_list:
                # 데이터 로드
                df = self._load_single_ticker_data(market, ticker)

                if df.empty:
                    print(f"  ⚠️ [{market}] {ticker}: 데이터 없음")
                    continue

                # 키 생성: "MARKET_TICKER"
                key = f"{market}_{ticker}"
                all_data[key] = df
                print(f"  ✅ {ticker}: {len(df):,}개 캔들")

        return all_data

    def _load_single_ticker_data(self, market, ticker):
        """단일 종목 데이터 로드"""

        df = self.db_manager.get_db_info_with_ticker(
            market=market,
            ticker=ticker,
            start_time=self.start_time,
            end_time=self.end_time
            )
        return df

    def _create_merged_timeline(self, all_data):
        """모든 종목의 타임스탬프를 병합하여 통합 타임라인 생성
        [Timestamp('2025-10-01 09:00:00'), Timestamp('2025-10-01 09:01:00'), ... 형태로.
        """
        # 모든 종목의 인덱스(타임스탬프) 수집
        all_timestamps = set()

        for key, df in all_data.items():
            all_timestamps.update(df.index)

        # 정렬된 타임라인 생성 - DatetimeIndex 반환
        timeline = pd.DatetimeIndex(sorted(all_timestamps))
        return timeline

    def _run_chronological_backtest(self, timeline, all_data):
        """시간순으로 백테스팅 실행"""
        total_ticks = len(timeline)
        log_interval = max(total_ticks // 20, 1)  # 5% 간격으로 로그 출력

        for idx, current_time in enumerate(timeline):
            # 진행률 로그
            if idx % log_interval == 0:
                progress = (idx / total_ticks) * 100
                print(f"⏳ 진행률: {progress:.1f}% ({idx:,}/{total_ticks:,}) | ⏰ {current_time}")

            # 각 종목에 대해 처리
            for key, df in all_data.items():
                # 현재 시간에 해당 종목의 데이터가 있는지 확인
                if current_time not in df.index:
                    continue

                market, ticker = key.split('_', 1)

                # 🔍 데이터 구조 확인 (첫 번째 반복에서만)
                if idx == 0:
                    print(f"\n🔍 [{key}] 데이터 구조 확인:")
                    print(f"   컬럼명: {df.columns.tolist()}")
                    print(f"   인덱스명: {df.index.name}")
                    print(f"   첫 번째 행 타입: {type(df.iloc[0])}")
                    print(f"   첫 번째 행:\n{df.iloc[0]}")

                print(f"\n🔍 [{current_time}] {market}_{ticker} 처리 시작")

                # 현재 시간의 데이터 추출
                # DataFrame에서 특정 시간(행)을 선택 → Series 반환
                # 예: df.loc[Timestamp] → Series(index=['Open','High','Low','Close','Volume'], values=[...])
                current_data = df.loc[current_time]

                # 🔍 current_data 타입 확인
                if idx == 0:
                    print(f"   current_data 타입: {type(current_data)}")
                    print(f"   current_data 내용:\n{current_data}")

                # Series인 경우
                if isinstance(current_data, pd.Series):
                    # Series의 인덱스 = 원래 DataFrame의 컬럼명 (['Open', 'High', 'Low', 'Close', 'Volume'])
                    # DB에서 소문자로 올 수 있으므로 첫 글자 대문자로 통일
                    current_data.index = current_data.index.str.capitalize()
                    print(f"   현재 캔들: Open={current_data['Open']}, High={current_data['High']}, Low={current_data['Low']}, Close={current_data['Close']}")
                else:
                    # DataFrame인 경우 (중복 인덱스)
                    print(f"   ⚠️ 경고: current_time에 중복 데이터 존재!")
                    current_data = current_data.iloc[0]
                    current_data.index = current_data.index.str.capitalize()
                    print(f"   현재 캔들: Open={current_data['Open']}, High={current_data['High']}, Low={current_data['Low']}, Close={current_data['Close']}")

                # 1. 매도 체크 (현재가가 목표가 도달 시)
                print(f"   📤 매도 주문 체크 중...")
                self._check_and_execute_sell_orders(ticker, current_data)

                # 2. 데이터 버퍼에 추가
                if key not in self.data_buffers:
                    self.data_buffers[key] = []
                    print(f"   🆕 {key} 버퍼 생성")

                # Series를 딕셔너리로 변환하여 추가 (성능 개선)
                self.data_buffers[key].append(current_data.to_dict())
                # print(f"   📊 버퍼 크기: {len(self.data_buffers[key])}/{self.batch}")

                # 3. 버퍼가 batch 크기 이상이면 전략 실행
                if len(self.data_buffers[key]) >= self.batch:
                    # 최근 batch 크기만큼만 유지
                    if len(self.data_buffers[key]) > self.batch:
                        self.data_buffers[key] = self.data_buffers[key][-self.batch:]
                        # print(f"   ✂️ 버퍼 크기 조정: {len(self.data_buffers[key])}개로 유지")

                    # DataFrame으로 변환 (딕셔너리 리스트 → DataFrame은 매우 빠름)
                    window_df = pd.DataFrame(self.data_buffers[key])

                    # 인덱스 설정 (시간 정보)
                    start_idx = df.index.get_loc(current_time) - self.batch + 1
                    window_df.index = df.index[start_idx:start_idx + len(window_df)]


                    print(f"   🎯 전략 실행 시작 (윈도우 크기: {len(window_df)})")
                    # 전략 실행
                    self._execute_strategy(market, ticker, window_df, current_time)
                else:
                    print(f"   ⏸️ 버퍼 부족으로 전략 실행 스킵 ({len(self.data_buffers[key])}/{self.batch})")

    def _check_and_execute_sell_orders(self, ticker, current_candle):
        """매도 주문 체크 및 체결"""
        if ticker not in self.sell_orders:
            print(f"      ℹ️ {ticker}에 대한 매도 주문 없음")
            return

        current_price = current_candle['High']
        print(f"      현재가(High): {current_price:,.2f}")
        print(f"      등록된 매도 주문: {len(self.sell_orders[ticker])}개")

        executed_prices = []

        for target_price, quantity in self.sell_orders[ticker].items():
            print(f"         목표가: {target_price:,.2f} | 수량: {quantity} | 체결 여부: {current_price >= target_price}")
            if current_price >= target_price:
                # 매도 실행
                market = self._get_market_from_ticker(ticker)
                test_machine = self.test_machines[market]


                test_machine.test_sell(
                    ticker=ticker,
                    qty=quantity,
                    price=target_price
                )
                executed_prices.append(target_price)
                print(f"         ✅ 매도 체결! {ticker} {quantity}개 @ {target_price:,.2f}")
                print(f"         ✅ 매도 완료! 현 자산: {self.assets}")

        # 체결된 주문 제거
        for price in executed_prices:
            del self.sell_orders[ticker][price]
            print(f"      🗑️ 체결 완료된 주문 삭제: {price:,.2f}")

    def _execute_strategy(self, market, ticker, window_df, current_time):
        """전략 로직 실행"""
        print(f"      🧮 전략 로직 실행 중...")

        # 1. 전처리
        print(f"         1단계: 데이터 전처리 중...")
        processed_df, restore_info = self.data_preprocesser(window_df)
        print(f"         ✅ 전처리 완료 (원본: {len(window_df)}행 → 처리: {len(processed_df)}행)")

        # 2. 전략 로직 실행
        print(f"         2단계: 매수 시그널 판단 중...")
        buy_signal, target_sell_price, quantity = self.strategy_logic(
            data_df=processed_df,
            restore_info=restore_info,
            **self.params
        )
        print(f"         매수 시그널: {buy_signal} | 목표 매도가: {target_sell_price} | 수량: {quantity}")

        # 3. 매수 시그널 발생 시 처리
        if buy_signal:
            now_price = window_df.iloc[-1]['Close']
            print(f"         🚀 매수 시그널 발생!")
            print(f"         현재가: {now_price:,.2f}")

            # 테스트 머신 가져오기
            test_machine = self.test_machines[market]
            print(f"         테스트 머신 준비 완료 (market: {market})")

            # 가격/수량 규격화 (매수용)
            original_price, original_qty = now_price, quantity
            buy_price, buy_quantity = test_machine.broker.normalize_order(
                target_price=now_price,
                qty=quantity
            )
            print(f"         규격화: 가격 {original_price:,.2f} → {buy_price:,.2f}, 수량 {original_qty} → {buy_quantity}")

            # 매수 실행
            print(f"         💳 매수 실행 중...")
            is_buy_success = test_machine.test_buy(
                ticker=ticker,
                qty=buy_quantity,
                price=buy_price
            )
            if is_buy_success:  # 매수를 성공한 경우, 매도주문 등록.
                print(f"         ✅ 매수 완료! 현재 자산: {self.assets}")

                # 매도 주문 등록 (목표가만 규격화, 수량은 매수한 그대로 사용)
                original_target = target_sell_price
                sell_price, _ = test_machine.broker.normalize_order(
                    target_price=target_sell_price,
                    qty=buy_quantity  # 이미 규격화된 매수 수량 사용
                )
                print(f"         📝 매도 주문 등록 중... (목표가: {original_target:,.2f} → {sell_price:,.2f}, 수량: {buy_quantity})")

                # 매도 주문에 매수한 수량 그대로 등록 (부동소수점 문제로 decimal 사용)
                current = Decimal(str(self.sell_orders[ticker].get(sell_price, 0)))
                to_add = Decimal(str(buy_quantity))
                self.sell_orders[ticker][sell_price] = float((current + to_add))

                print(f"⏰ {current_time} | 💰 [{market}] {ticker} 매수")
                print(f"   매수가: {buy_price:,.2f} | 수량: {buy_quantity} | 목표가: {sell_price:,.2f}")
                print(f"   💼 등록된 매도 주문 현황: {dict(self.sell_orders[ticker])}")
        else:
            print(f"         ⏸️ 매수 시그널 없음 - 대기")



    def _get_market_from_ticker(self, ticker):
        """ticker로부터 market 추출 (data_buffers의 키에서)"""
        for key in self.data_buffers.keys():
            if key.endswith(f"_{ticker}"):
                return key.split('_')[0]
        return None

    def _liquidate_all_remaining(self, all_data):
        """모든 남은 보유 자산 청산"""
        print("\n" + "="*80)
        print("🔄 잔여 자산 청산 중... 현 자산은..!")
        print("="*80)
        print(self.assets)

        for key, df in all_data.items():
            market, ticker = key.split('_', 1)

            if ticker in self.assets and self.assets[ticker] > 0:
                quantity = self.assets[ticker]
                last_price = df.iloc[-1]['Close']

                test_machine = self.test_machines[market]
                test_machine.test_sell(
                    ticker=ticker,
                    qty=quantity,
                    price=last_price
                )

                print(f"   [{market}] {ticker}: {quantity} 개 @ {last_price:,.2f}")

    def _print_final_result(self):
        """최종 결과 출력"""
        final_krw = self.assets.get('krw', 0)
        profit = final_krw - self.initial_krw
        profit_rate = (profit / self.initial_krw) * 100

        print("\n" + "="*80)
        print("🎉 백테스팅 완료")
        print("="*80)
        print(f"💰 초기 자산: {self.initial_krw:,.0f} KRW")
        print(f"💰 최종 자산: {final_krw:,.0f} KRW")
        print(f"📈 수익: {profit:,.0f} KRW ({profit_rate:+.2f}%)")
        print(f"📊 전체 자산 현황: {self.assets}")
        print("="*80 + "\n")

        return final_krw


if __name__ == "__main__":
    # 로그 파일 설정 (콘솔 출력을 파일로 저장)
    from datetime import datetime
    import sys
    import os

    # 로그 파일 경로: j3_1_back_test_personal_setting 폴더
    log_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'j3_1_back_test_personal_setting', 'logs')
    os.makedirs(log_dir, exist_ok=True)  # 폴더가 없으면 생성
    
    log_filename = os.path.join(log_dir, f'backtest_log_{datetime.now().strftime("%Y%m%d_%H%M%S")}.txt')
    log_file = open(log_filename, 'w', encoding='utf-8')


    # stdout을 파일과 콘솔 모두에 출력하는 클래스
    class Tee:
        def __init__(self, *files):
            self.files = files

        def write(self, data):
            for f in self.files:
                f.write(data)
                f.flush()

        def flush(self):
            for f in self.files:
                f.flush()


    # 원본 stdout 백업
    original_stdout = sys.stdout
    # stdout을 파일과 콘솔 모두에 출력
    sys.stdout = Tee(original_stdout, log_file)

    print(f"📝 로그 파일: {log_filename}")
    print("=" * 80)

    try:
        # 백테스팅 실행
        engine = BacktestEngine()
        engine.run_backtest()

        # 최종 수익률 확인
        print(f"최종 KRW: {engine.assets.get('krw', 0):,.0f}")
    finally:
        # 로그 파일 닫기
        sys.stdout = original_stdout
        log_file.close()
        print(f"\n✅ 로그가 저장되었습니다: {log_filename}")
