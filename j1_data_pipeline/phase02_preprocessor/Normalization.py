# 데이터에서의 간단한 가공.
import pandas as pd

from j1_data_pipeline.phase02_preprocessor.base_preprocessor import DataPreprocessor

class NormalizeByLastClose(DataPreprocessor):
    '''모든 값을 최종값으로 나눈다. 비교를 위한 규격화를 위해.(볼륨 제외.)'''
    def __init__(self):
        self.restore_info = None

    def do_process(self, base_df):
        last_close = base_df['Close'].iloc[-1]  # 마지막 close 값
        df_normalized = base_df.copy()  # 원본 데이터프레임 복사
        df_normalized[['Open', 'Close', 'High', 'Low']] = base_df[['Open', 'Close', 'High', 'Low']].div(last_close)
        restore_info = float(last_close)
        self.restore_info = restore_info
        return df_normalized, restore_info

    def restore(self, df_normalized):
        '''다시 원래 값으로 되돌리기.'''
        df_restored = df_normalized.copy() # 정규화된 데이터프레임 복사

        # 정규화했던 컬럼들을 다시 last_close 값으로 곱해 원래 값으로 되돌림
        df_restored[['Open', 'Close', 'High', 'Low']] = df_normalized[['Open', 'Close', 'High', 'Low']].mul(self.restore_info)
        return df_restored


class StandardScaler(DataPreprocessor):
    '''표준화(평균 0, 분산 1)를 수행한다. 통계적 분석에 적합.(볼륨 제외.)'''
    def __init__(self):
        self.restore_info = None

    def do_process(self, base_df):
        price_columns = ['Open', 'High', 'Low', 'Close']
        df_normalized = base_df.copy()

        # 각 컬럼별로 평균과 표준편차 계산
        means = base_df[price_columns].mean()
        stds = base_df[price_columns].std()

        # 표준화: (x - mean) / std
        df_normalized[price_columns] = (base_df[price_columns] - means) / stds

        restore_info = {'means': means.to_dict(), 'stds': stds.to_dict()}
        self.restore_info = restore_info
        return df_normalized, restore_info

    def restore(self, df_normalized):
        '''표준화된 데이터를 원래대로 복구'''
        df_restored = df_normalized.copy()
        price_columns = ['Open', 'High', 'Low', 'Close']

        means = pd.Series(self.restore_info['means'])
        stds = pd.Series(self.restore_info['stds'])

        # 복구: (x * std) + mean
        df_restored[price_columns] = df_normalized[price_columns] * stds + means
        return df_restored


class NormalizeByMedian(DataPreprocessor):
    '''모든 값을 중간값으로 나눈다. 이상치에 강건한 정규화.(볼륨 제외.)'''
    def __init__(self):
        self.restore_info = None

    def do_process(self, base_df):
        price_columns = ['Open', 'High', 'Low', 'Close']
        df_normalized = base_df.copy()

        # 각 컬럼별로 중간값 계산
        medians = base_df[price_columns].median()

        # 중간값으로 나누기
        df_normalized[price_columns] = base_df[price_columns].div(medians)

        restore_info = medians.to_dict()
        self.restore_info = restore_info
        return df_normalized, restore_info

    def restore(self, df_normalized):
        '''중간값으로 정규화된 데이터를 원래대로 복구'''
        df_restored = df_normalized.copy()
        price_columns = ['Open', 'High', 'Low', 'Close']

        medians = pd.Series(self.restore_info)

        # 복구: x * median
        df_restored[price_columns] = df_normalized[price_columns].mul(medians)
        return df_restored


if __name__ == "__main__":
    # 예시 데이터 생성 (실제 주식 데이터처럼 보이도록)
    data = {
        'Open': [100, 102, 105, 103, 106, 108, 110, 109, 112, 115],
        'High': [103, 106, 107, 105, 108, 111, 112, 111, 114, 117],
        'Low': [99, 101, 103, 102, 104, 107, 109, 108, 110, 113],
        'Close': [102, 105, 103, 104, 108, 110, 109, 111, 114, 116],  # 마지막 값이 116
        'Volume': [1000, 1200, 1100, 1300, 1050, 1400, 1150, 1250, 1350, 1500]
    }
    base_df = pd.DataFrame(data)
    print("--- 원본 DataFrame ---")
    print(base_df)
    print("\n" + "="*50 + "\n")

    # 1. NormalizeByLastClose 테스트
    print("1. NormalizeByLastClose 테스트")
    normalizer1 = NormalizeByLastClose()
    df_normalized1, restore_info1 = normalizer1.do_process(base_df)
    print("--- 정규화 된 DataFrame ---")
    print(df_normalized1)

    df_restored1 = normalizer1.restore(df_normalized1)
    print("--- 복구된 DataFrame ---")
    print(df_restored1)
    print(f"복구된 DataFrame 마지막 Close 값: {df_restored1['Close'].iloc[-1]}")
    print("\n" + "-"*50 + "\n")

    # 2. StandardScaler 테스트
    print("2. StandardScaler 테스트")
    scaler = StandardScaler()
    df_normalized2, restore_info2 = scaler.do_process(base_df)
    print("--- 표준화된 DataFrame ---")
    print(df_normalized2)

    df_restored2 = scaler.restore(df_normalized2)
    print("--- 복구된 DataFrame ---")
    print(df_restored2)
    print(f"복구된 DataFrame 마지막 Close 값: {df_restored2['Close'].iloc[-1]}")
    print("\n" + "-"*50 + "\n")

    # 3. NormalizeByMedian 테스트
    print("3. NormalizeByMedian 테스트")
    normalizer3 = NormalizeByMedian()
    df_normalized3, restore_info3 = normalizer3.do_process(base_df)
    print("--- 중간값으로 정규화된 DataFrame ---")
    print(df_normalized3)

    df_restored3 = normalizer3.restore(df_normalized3)
    print("--- 복구된 DataFrame ---")
    print(df_restored3)
    print(f"복구된 DataFrame 마지막 Close 값: {df_restored3['Close'].iloc[-1]}")

    print("\n" + "="*50)
    print("모든 테스트 완료!")
