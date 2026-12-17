"""
DB 관리자 (팩토리 패턴)

설정에 따라 적절한 DB 클라이언트를 자동으로 선택합니다.
외부(examples)에서 설정 함수를 받아서 사용합니다.
"""
import re
from typing import Any, Dict, Optional

import pandas as pd
from j3_infrastructure.database.db_client.mysql_client import MySQLClient
from j3_infrastructure.database.db_client.sqlite_client import SQLiteClient


class UnifiedDBClient:
    """DB 클라이언트 팩토리 및 통합 인터페이스"""

    @staticmethod
    def _build_table_name(market: str, ticker: str, timeframe: Optional[str] = None) -> str:
        """시장/종목/간격으로 테이블명을 만든다. 간격이 없으면 레거시 이름을 쓴다."""
        parts = [str(market), str(ticker)]
        if timeframe is not None:
            normalized_timeframe = str(timeframe).strip().lower()
            if not normalized_timeframe or not re.fullmatch(r"[a-z0-9]+", normalized_timeframe):
                raise ValueError(f"잘못된 데이터 간격: {timeframe!r}")
            parts.append(normalized_timeframe)
        return "_".join(parts)

    def __init__(self, db_config_getter=None):
        """
        DB 연결 초기화 - 설정에 따라 자동으로 클라이언트 선택

        Args:
            db_config_getter: DB 설정을 반환하는 함수 (example의 get_db_config)
                             None이면 기본 설정 사용 시도
        """
        if db_config_getter is None:
            raise ValueError("db_config_getter가 필요합니다. example의 get_db_config를 전달하세요.")

        db_config = db_config_getter()
        db_type = db_config['type']
        config = db_config['config']

        # 팩토리 패턴으로 클라이언트 선택
        if db_type == 'mysql':
            self.client = MySQLClient(config)
        elif db_type == 'sqlite':
            self.client = SQLiteClient(config)
        else:
            raise ValueError(f"지원하지 않는 DB 타입: {db_type}. (mysql, sqlite만 지원)")

        self.db_type = db_type

    # ========== 편의 메서드들 (클라이언트 메서드 직접 노출) ==========

    def get_tables(self) -> list:
        """DB의 모든 테이블 목록 조회"""
        return self.client.get_tables()

    def close(self) -> None:
        """DB 엔진의 풀과 연결을 정리한다."""
        engine = getattr(self.client, "db_engine", None)
        if engine is not None:
            engine.dispose()

    def get_data(
        self,
        market: str,
        ticker: str,
        start_time: str = None,
        end_time: str = None,
        timeframe: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        시장과 티커로 데이터 조회

        Args:
            market: 시장 타입 (예: 'upbit', 'binance')
            ticker: 종목 코드
            start_time: 시작 시간 (optional)
            end_time: 종료 시간 (optional)
            timeframe: 데이터 간격. 생략하면 기존 레거시 테이블명을 사용

        Returns:
            pandas DataFrame (Time 인덱스, Open/High/Low/Close/Volume 컬럼)
        """
        table_name = self._build_table_name(market, ticker, timeframe)
        print(f"📊 테이블 조회: {table_name} ({self.db_type})")
        return self.client.get_data(table_name, start_time, end_time)

    def load_backtest_data(self,
                           accounts: Dict[str, Dict[str, Any]],
                           start_time: str = None,
                           end_time: str = None,
                           verbose: bool = True,
                           timeframe: Optional[str] = None) -> Dict[tuple, pd.DataFrame]:
        """백테스트용 전체 데이터 로드.

        Args:
            accounts: step01_config.accounts 형태의 dict
            start_time: 조회 시작 시각
            end_time: 조회 종료 시각
            verbose: 로딩 로그 출력 여부
            timeframe: 조회할 데이터 간격. 생략하면 레거시 테이블명을 사용

        Returns:
            {(market, ticker): DataFrame}
        """
        data: Dict[tuple, pd.DataFrame] = {}

        for _, acc in accounts.items():
            market = acc['market']
            buy_tickers = acc.get('buy_watch_tickers', [])
            sell_tickers = acc.get('sell_watch_tickers') or buy_tickers

            for ticker in dict.fromkeys(buy_tickers + sell_tickers):
                key = (market, ticker)
                if key in data:
                    continue

                try:
                    df = self.get_data(
                        market=market,
                        ticker=ticker,
                        start_time=start_time,
                        end_time=end_time,
                        timeframe=timeframe,
                    )
                    if df is not None and not df.empty:
                        data[key] = df
                        if verbose:
                            print(f"  ✅ {market}/{ticker}: {len(df)}개")
                    elif verbose:
                        print(f"  ⚠️ {market}/{ticker}: 데이터 없음")
                except Exception as e:
                    if verbose:
                        print(f"  ❌ {market}/{ticker}: {e}")

        return data

    def get_date_range(self, market: str, ticker: str, timeframe: Optional[str] = None) -> tuple:
        """
        특정 종목의 데이터 날짜 범위 조회

        Args:
            market: 시장 타입
            ticker: 종목 코드

        Returns:
            (oldest_date, newest_date) 튜플
        """
        table_name = self._build_table_name(market, ticker, timeframe)
        oldest, newest = self.client.get_date_range(table_name)
        print(f"📅 [{market}] {ticker}: {oldest} ~ {newest}")
        return oldest, newest

    def upsert_data(
        self, market: str, ticker: str, df: pd.DataFrame, timeframe: Optional[str] = None
    ):
        """
        데이터 삽입/업데이트 (UPSERT)

        Args:
            market: 시장 타입
            ticker: 종목 코드
            df: 저장할 DataFrame (Time 인덱스 필수)
            timeframe: 저장할 데이터 간격. 생략하면 레거시 테이블명을 사용
        """
        table_name = self._build_table_name(market, ticker, timeframe)
        self.client.upsert_data(table_name, df)

    def create_table(
        self, market: str, ticker: str, df: pd.DataFrame, timeframe: Optional[str] = None
    ):
        """
        테이블 생성

        Args:
            market: 시장 타입
            ticker: 종목 코드
            df: 스키마 추론용 DataFrame
        """
        table_name = self._build_table_name(market, ticker, timeframe)
        self.client.create_table(table_name, df)

    def table_exists(self, market: str, ticker: str, timeframe: Optional[str] = None) -> bool:
        """테이블 존재 여부 확인"""
        table_name = self._build_table_name(market, ticker, timeframe)
        return self.client.table_exists(table_name)

    def get_row_count(self, market: str, ticker: str, timeframe: Optional[str] = None) -> int:
        """테이블 행 개수 조회"""
        table_name = self._build_table_name(market, ticker, timeframe)
        return self.client.get_row_count(table_name)

    # ========== 레거시 호환성 메서드 (기존 코드 지원) ==========

    def get_db_info_with_ticker(self, market: str, ticker: str, start_time: str, end_time: str) -> pd.DataFrame:
        """레거시 메서드 (get_data와 동일)"""
        return self.get_data(market, ticker, start_time, end_time)

    @property
    def db_engine(self):
        """레거시 코드 호환: 직접 engine 접근"""
        return self.client.db_engine

    @property
    def database_name(self):
        """레거시 코드 호환: DB명 접근"""
        return self.client.database_name

    def __repr__(self):
        return f"DBManager(type={self.db_type}, client={self.client})"


if __name__ == "__main__":
    # 사용 예제
    print("⚠️  DBManager는 db_config_getter가 필요합니다.")
    print("    examples/step01_config.py의 get_db_config를 사용하세요.\n")

    # 예시: example의 설정을 사용하는 경우
    try:
        # example의 설정 import (실제 사용 시)
        import sys
        import os
        example_path = os.path.join(os.path.dirname(__file__), '..', '..', 'phase02_backtest', 'examples')
        sys.path.insert(0, example_path)

        from step01_config import get_db_config

        # DBManager 초기화 (db_config_getter 전달)
        db_manager = UnifiedDBClient(db_config_getter=get_db_config)

        print(f"\n{'='*80}")
        print(f"📋 사용 가능한 테이블 목록 ({db_manager.db_type})")
        print(f"{'='*80}")

        tables = db_manager.get_tables()
        for table in tables:
            print(f"  - {table}")

        print(f"\n총 {len(tables)}개 테이블")

    except ImportError as e:
        print(f"❌ examples/step01_config.py를 찾을 수 없습니다: {e}")
        print("\n사용 방법:")
        print("  from step01_config import get_db_config")
        print("  db_manager = DBManager(db_config_getter=get_db_config)")
    except Exception as e:
        print(f"❌ 오류 발생: {e}")
        print("\ndb_config_getter를 전달해야 합니다:")
        print("  DBManager(db_config_getter=config.get_db_config)")
