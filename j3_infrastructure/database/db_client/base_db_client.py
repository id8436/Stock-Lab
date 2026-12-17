"""
DB 클라이언트 기본 추상 클래스

모든 DB 클라이언트가 구현해야 하는 공통 인터페이스를 정의합니다.
j1_data_pipeline의 거래소 클라이언트 구조와 동일한 패턴입니다.
"""
from abc import ABC, abstractmethod
import pandas as pd
from sqlalchemy import create_engine


class BaseDBClient(ABC):
    """DB 클라이언트 베이스 클래스"""

    def __init__(self, config: dict):
        """
        Args:
            config: DB 연결 설정 딕셔너리
        """
        self.config = config
        self.db_engine = None
        self.database_name = None
        self._connect()

    @abstractmethod
    def _connect(self):
        """DB 연결 (각 DB별로 구현)"""
        pass

    @abstractmethod
    def get_tables(self) -> list:
        """DB의 모든 테이블 목록 조회"""
        pass

    @abstractmethod
    def create_table(self, table_name: str, df: pd.DataFrame):
        """테이블 생성 (존재하지 않을 경우)"""
        pass

    @abstractmethod
    def upsert_data(self, table_name: str, df: pd.DataFrame):
        """데이터 삽입 또는 업데이트"""
        pass

    def get_data(self, table_name: str, start_time: str = None, end_time: str = None,
                 time_column: str = 'Time') -> pd.DataFrame:
        """
        테이블에서 데이터 조회 (공통 로직)

        Args:
            table_name: 테이블명
            start_time: 시작 시간 (optional)
            end_time: 종료 시간 (optional)
            time_column: 시간 컬럼명 (기본: 'Time')

        Returns:
            pandas DataFrame
        """
        if start_time and end_time:
            query = f"SELECT * FROM {table_name} WHERE {time_column} BETWEEN '{start_time}' AND '{end_time}'"
        else:
            query = f"SELECT * FROM {table_name}"

        df = pd.read_sql(query, self.db_engine, parse_dates=[time_column], index_col=time_column)

        # 컬럼명을 첫 글자 대문자로 통일 (Open, High, Low, Close, Volume)
        df.columns = df.columns.str.capitalize()

        return df

    def get_date_range(self, table_name: str, time_column: str = 'Time') -> tuple:
        """
        테이블의 최소/최대 날짜 조회 (공통 로직)

        Args:
            table_name: 테이블명
            time_column: 시간 컬럼명

        Returns:
            (oldest_date, newest_date) 튜플
        """
        query = f"SELECT MIN({time_column}) AS oldest_date, MAX({time_column}) AS newest_date FROM {table_name}"
        df = pd.read_sql(query, self.db_engine)

        oldest_date = df['oldest_date'].iloc[0]
        newest_date = df['newest_date'].iloc[0]

        return oldest_date, newest_date

    def table_exists(self, table_name: str) -> bool:
        """테이블 존재 여부 확인"""
        tables = self.get_tables()
        return table_name in tables

    def get_row_count(self, table_name: str) -> int:
        """테이블 행 개수 조회"""
        query = f"SELECT COUNT(*) as count FROM {table_name}"
        df = pd.read_sql(query, self.db_engine)
        return df['count'].iloc[0]

    def execute_query(self, query: str) -> pd.DataFrame:
        """커스텀 쿼리 실행"""
        return pd.read_sql(query, self.db_engine)

    def __repr__(self):
        return f"{self.__class__.__name__}(database={self.database_name})"

