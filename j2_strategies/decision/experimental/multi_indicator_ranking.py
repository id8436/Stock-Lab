"""
Multi-Indicator Ranking System (복합 지표 순위 시스템)

여러 기술적 지표의 점수를 합산하여 종목 순위를 매기는 시스템

전략 개요:
- 5가지 기술적 지표의 점수를 합산
- 점수가 높은 상위 N개 종목 선정
- 포트폴리오 구성 전략

사용 지표:
1. MACD 오실레이터 (추세 전환)
2. MFI (과매수/과매도)
3. Volume Profile (매물대)
4. Moving Average Cross (이동평균선)
5. Granville Law (그랜빌 법칙)

출력:
- index_for_crypto.xlsx: 암호화폐 순위
- index_for_stock.xlsx: 주식 순위

Note:
- experimental에 위치 (아직 검증 단계)
- validated/composite/로 승격 가능성
- 원본: 없어질 것들/strategys/make_index.py
"""

import pandas as pd
from typing import List, Dict, Optional
import os

# 기술적 지표 전략 import
from j2_strategy.decision.validated.technical_indicators import (
    MACDOscillatorStrategy,
    MoneyFlowIndexStrategy,
    VolumeProfileStrategy,
    MovingAverageCrossStrategy,
    GranvilleLawStrategy
)


class MultiIndicatorRanking:
    """
    복합 지표 순위 시스템

    여러 기술적 지표의 점수를 합산하여 종목 순위 매기기
    """

    def __init__(self, strategies: Optional[List] = None):
        """
        Args:
            strategies: 사용할 전략 리스트 (None이면 기본 5개 사용)
        """
        if strategies is None:
            self.strategies = [
                MACDOscillatorStrategy(name='macd'),
                MoneyFlowIndexStrategy(name='mfi'),
                VolumeProfileStrategy(name='volume_profile'),
                MovingAverageCrossStrategy(name='ma_cross'),
                GranvilleLawStrategy(name='granville')
            ]
        else:
            self.strategies = strategies

    def calculate_ticker_score(
        self,
        df: pd.DataFrame,
        normalize: bool = True
    ) -> Dict[str, float]:
        """
        단일 종목의 지표별 점수 계산

        Args:
            df: OHLCV 데이터프레임
            normalize: 정규화 여부

        Returns:
            {strategy_name: score} 사전
        """
        scores = {}

        # 정규화
        if normalize:
            from j1_data_pipeline.phase02_preprocessor.normalizers import normalize_by_last_close
            df_norm, restore_info = normalize_by_last_close(df)
        else:
            df_norm = df
            restore_info = None

        # 각 전략별 신호 생성 및 점수 계산
        for strategy in self.strategies:
            try:
                signal = strategy.generate_signal(df_norm, restore_info)

                # 매수 신호면 양수, 매도 신호면 음수
                if signal.is_buy():
                    score = signal.confidence
                elif signal.is_sell():
                    score = -signal.confidence
                else:
                    score = 0.0

                scores[strategy.name] = score

            except Exception as e:
                # 에러 발생 시 0점
                scores[strategy.name] = 0.0

        # 총점 계산
        scores['total'] = sum(scores.values())

        return scores

    def rank_tickers(
        self,
        tickers: List[str],
        data_fetcher,  # j1의 데이터 수집 객체
        top_n: int = 10,
        min_score: float = 0.0
    ) -> pd.DataFrame:
        """
        여러 종목의 순위 매기기

        Args:
            tickers: 종목 코드 리스트
            data_fetcher: 데이터 수집 객체 (get_ticker_df 메서드 필요)
            top_n: 상위 몇 개 선정
            min_score: 최소 점수 (이하는 제외)

        Returns:
            순위 데이터프레임
        """
        results = []

        for ticker in tickers:
            try:
                # 데이터 가져오기
                df = data_fetcher.get_ticker_df(ticker)

                if df is None or len(df) < 30:
                    continue

                # 최근 데이터만 사용
                df = df[-100:]

                # 점수 계산
                scores = self.calculate_ticker_score(df)

                # 결과 저장
                result = {'ticker': ticker}
                result.update(scores)
                results.append(result)

            except Exception as e:
                print(f"❌ {ticker} 처리 실패: {e}")
                continue

        # 데이터프레임 생성
        df_results = pd.DataFrame(results)

        # 최소 점수 필터링
        df_results = df_results[df_results['total'] >= min_score]

        # 총점 기준 정렬
        df_results = df_results.sort_values('total', ascending=False)

        # 상위 N개 선정
        df_results = df_results.head(top_n)

        return df_results

    def save_rankings(
        self,
        df_crypto: pd.DataFrame,
        df_stock: pd.DataFrame,
        output_dir: str = './outputs'
    ):
        """
        순위 결과 저장

        Args:
            df_crypto: 암호화폐 순위
            df_stock: 주식 순위
            output_dir: 출력 디렉토리
        """
        os.makedirs(output_dir, exist_ok=True)

        crypto_file = os.path.join(output_dir, 'index_for_crypto.xlsx')
        stock_file = os.path.join(output_dir, 'index_for_stock.xlsx')

        df_crypto.to_excel(crypto_file, index=False)
        df_stock.to_excel(stock_file, index=False)

        print(f"✅ 암호화폐 순위 저장: {crypto_file}")
        print(f"✅ 주식 순위 저장: {stock_file}")


# 사용 예시
if __name__ == '__main__':
    """
    실행 방법:
    1. j1의 데이터 수집 객체 준비
    2. 티커 리스트 준비
    3. 순위 매기기
    
    주의: 실제 실행하려면 주석 해제 필요
    """

    # # 예시: 빗썸 데이터 사용
    # from j1_data_pipeline.phase01_trading_engine.bithumb import BithumbMachine
    #
    # # 데이터 수집 객체
    # data_fetcher = BithumbMachine()
    #
    # # 티커 리스트
    # crypto_tickers = ['BTC', 'ETH', 'XRP', 'ADA', 'SOL', 'DOT', 'DOGE', 'MATIC', 'LINK', 'UNI']
    #
    # # 순위 시스템 생성
    # ranker = MultiIndicatorRanking()
    #
    # # 암호화폐 순위 매기기
    # df_crypto = ranker.rank_tickers(
    #     tickers=crypto_tickers,
    #     data_fetcher=data_fetcher,
    #     top_n=5,
    #     min_score=0.5
    # )
    #
    # print("\n🏆 상위 암호화폐:")
    # print(df_crypto[['ticker', 'total', 'macd', 'mfi', 'volume_profile', 'ma_cross', 'granville']])
    #
    # # 저장
    # ranker.save_rankings(df_crypto, pd.DataFrame(), './outputs')

    print("MultiIndicatorRanking 시스템")
    print("사용하려면 위 주석을 해제하고 실행하세요.")

