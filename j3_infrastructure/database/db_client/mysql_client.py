"""
MySQL 전용 클라이언트

MySQL 특화 쿼리 및 기능을 구현합니다.
"""
import pandas as pd
from sqlalchemy import create_engine, text
from j3_infrastructure.database.db_client.base_db_client import BaseDBClient


class MySQLClient(BaseDBClient):
    """MySQL 전용 클라이언트"""

    def _connect(self):
        """MySQL 연결"""
        connection_string = "mysql+pymysql://{user}:{pw}@{host}:{port}/{db}?charset={charset}".format(
            user=self.config['user'],
            pw=self.config['password'],
            host=self.config['host'],
            port=self.config.get('port', 3306),
            db=self.config['database'],
            charset=self.config.get('charset', 'utf8mb4')
        )

        self.db_engine = create_engine(connection_string)
        self.database_name = self.config['database']

        print(f"✅ MySQL 연결: {self.config['host']}:{self.config.get('port', 3306)}/{self.database_name}")

    def get_tables(self) -> list:
        """MySQL의 모든 테이블 목록 조회"""
        query = f"""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = '{self.database_name}';
        """
        df_tables = pd.read_sql(query, self.db_engine)
        return df_tables['table_name'].tolist()

    def create_table(self, table_name: str, df: pd.DataFrame):
        """
        MySQL 테이블 생성 (PRIMARY KEY 포함)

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
            column_defs.append(f"`{pk_col_name}` DATETIME NOT NULL")
        elif pd.api.types.is_integer_dtype(df.index):
            column_defs.append(f"`{pk_col_name}` BIGINT NOT NULL")
        else:
            column_defs.append(f"`{pk_col_name}` VARCHAR(255) NOT NULL")

        # 일반 컬럼들
        for col_name, dtype in df.dtypes.items():
            if pd.api.types.is_integer_dtype(dtype):
                column_defs.append(f"`{col_name}` BIGINT")
            elif pd.api.types.is_float_dtype(dtype):
                column_defs.append(f"`{col_name}` DOUBLE")
            elif pd.api.types.is_bool_dtype(dtype):
                column_defs.append(f"`{col_name}` BOOLEAN")
            elif pd.api.types.is_object_dtype(dtype):
                column_defs.append(f"`{col_name}` VARCHAR(255)")
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                column_defs.append(f"`{col_name}` DATETIME")
            else:
                column_defs.append(f"`{col_name}` TEXT")

        # PRIMARY KEY 제약 조건
        column_defs.append(f"PRIMARY KEY (`{pk_col_name}`)")

        # 테이블 생성 SQL
        create_sql = f"""
        CREATE TABLE IF NOT EXISTS `{table_name}` (
            {', '.join(column_defs)}
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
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
        MySQL UPSERT (INSERT ... ON DUPLICATE KEY UPDATE)

        Args:
            table_name: 테이블명
            df: 삽입할 DataFrame
        """
        if df.empty:
            print(f"⚠️ DataFrame이 비어있어 삽입을 건너뜁니다: {table_name}")
            return

        # 테이블이 없으면 먼저 생성
        if not self.table_exists(table_name):
            self.create_table(table_name, df)

        # 인덱스를 컬럼으로 변환
        index_col_name = df.index.name if df.index.name else 'index'
        df_to_insert = df.copy()
        df_to_insert.reset_index(inplace=True)

        # 컬럼 및 플레이스홀더 생성
        cols = ', '.join([f'`{col}`' for col in df_to_insert.columns])
        val_placeholders = ', '.join(['%s' for _ in df_to_insert.columns])

        # UPDATE 절 (PRIMARY KEY 제외)
        update_cols = ', '.join([
            f'`{col}` = VALUES(`{col}`)'
            for col in df_to_insert.columns if col != index_col_name
        ])

        # UPSERT 쿼리
        sql = f"""
        INSERT INTO `{table_name}` ({cols})
        VALUES ({val_placeholders})
        ON DUPLICATE KEY UPDATE {update_cols};
        """

        # 데이터 변환
        data_to_insert = [tuple(row) for row in df_to_insert.values]

        # 실행
        with self.db_engine.connect() as connection:
            with connection.begin():
                cursor = connection.connection.cursor()
                try:
                    cursor.executemany(sql, data_to_insert)
                    print(f"✅ {len(data_to_insert)}개 데이터 UPSERT 완료: {table_name}")
                except Exception as e:
                    print(f"❌ UPSERT 실패 ({table_name}): {e}")
                finally:
                    cursor.close()

