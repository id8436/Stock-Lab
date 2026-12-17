"""
SQLite 전용 클라이언트

SQLite 특화 쿼리 및 기능을 구현합니다.
"""
import pandas as pd
from sqlalchemy import create_engine, text
from j3_infrastructure.database.db_client.base_db_client import BaseDBClient


class SQLiteClient(BaseDBClient):
    """SQLite 전용 클라이언트"""

    def _connect(self):
        """SQLite 연결"""
        db_path = self.config['database_path']
        connection_string = f"sqlite:///{db_path}"

        self.db_engine = create_engine(connection_string)
        self.database_name = db_path

        print(f"✅ SQLite 연결: {db_path}")

    def get_tables(self) -> list:
        """SQLite의 모든 테이블 목록 조회"""
        query = """
        SELECT name as table_name
        FROM sqlite_master
        WHERE type='table' AND name NOT LIKE 'sqlite_%';
        """
        df_tables = pd.read_sql(query, self.db_engine)
        return df_tables['table_name'].tolist()

    def create_table(self, table_name: str, df: pd.DataFrame):
        """
        SQLite 테이블 생성 (PRIMARY KEY 포함)

        Args:
            table_name: 테이블명
            df: 스키마 추론용 DataFrame (인덱스가 PRIMARY KEY가 됨)
        """
        if df.empty:
            print(f"⚠️ DataFrame이 비어있어 테이블 생성을 건너뜁니다: {table_name}")
            return

        pk_col_name = df.index.name
        if not pk_col_name:
            raise ValueError("DataFrame 인덱스에 이름이 필요합니다 (예: 'Time')")

        # 컬럼 정의 생성
        column_defs = []

        # PRIMARY KEY 컬럼 (인덱스)
        if pd.api.types.is_datetime64_any_dtype(df.index):
            column_defs.append(f"{pk_col_name} TEXT NOT NULL")
        elif pd.api.types.is_integer_dtype(df.index):
            column_defs.append(f"{pk_col_name} INTEGER NOT NULL")
        else:
            column_defs.append(f"{pk_col_name} TEXT NOT NULL")

        # 일반 컬럼들
        for col_name, dtype in df.dtypes.items():
            if pd.api.types.is_integer_dtype(dtype):
                column_defs.append(f"{col_name} INTEGER")
            elif pd.api.types.is_float_dtype(dtype):
                column_defs.append(f"{col_name} REAL")
            elif pd.api.types.is_bool_dtype(dtype):
                column_defs.append(f"{col_name} INTEGER")  # SQLite에 BOOLEAN 없음
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                column_defs.append(f"{col_name} TEXT")
            else:
                column_defs.append(f"{col_name} TEXT")

        # PRIMARY KEY 제약 조건
        column_defs.append(f"PRIMARY KEY ({pk_col_name})")

        # 테이블 생성 SQL
        create_sql = f"""
        CREATE TABLE IF NOT EXISTS {table_name} (
            {', '.join(column_defs)}
        );
        """

        with self.db_engine.connect() as connection:
            try:
                connection.execute(text(create_sql))
                connection.commit()
                print(f"✅ 테이블 생성/확인 완료: {table_name}")
            except Exception as e:
                print(f"❌ 테이블 생성 실패 ({table_name}): {e}")

    def upsert_data(self, table_name: str, df: pd.DataFrame):
        """
        SQLite 데이터 삽입/업데이트
        - 새로운 데이터는 추가
        - 중복되는 시간의 데이터는 업데이트
        - 다른 시간의 기존 데이터는 보존

        Args:
            table_name: 테이블명
            df: 삽입할 DataFrame
        """
        if df.empty:
            print(f"⚠️ DataFrame이 비어있어 삽입을 건너뜁니다: {table_name}")
            return

        if df.index.name is None:
            raise ValueError("DataFrame 인덱스에 이름이 필요합니다 (예: 'Time')")
        time_column = str(df.index.name)

        incoming = df.copy()
        incoming.index.name = time_column
        if self.table_exists(table_name):
            existing = pd.read_sql_query(
                f"SELECT * FROM {table_name}",
                self.db_engine,
                parse_dates=[time_column],
                index_col=time_column,
            )
            existing.index.name = time_column
            combined = pd.concat([existing, incoming], axis=0, sort=False)
            combined = combined[~combined.index.duplicated(keep="last")].sort_index()
        else:
            combined = incoming

        df_to_insert = combined.reset_index()
        try:
            df_to_insert.to_sql(table_name, self.db_engine, if_exists='replace', index=False)
            print(f"✅ {len(df_to_insert)}개 데이터 저장 완료: {table_name}")
        except Exception as e:
            print(f"❌ 데이터 저장 실패 ({table_name}): {e}")
            raise e

