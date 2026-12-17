"""
전략 조합용 실행 파이프라인.

전처리기와 전략 객체를 묶어 하나의 실행 단위처럼 사용할 수 있게 해준다.
"""


class StrategyPipeline:
    """전처리기 + 전략 객체 조합 실행기."""

    def __init__(self, Strategy, DataPreprocessor=None, **params):
        self.data_preprocessor = DataPreprocessor() if DataPreprocessor else None
        self.strategy_obj = Strategy(**params)

    def do_process(self, data_df):
        """전처리 후 전략 신호를 생성한다."""
        if self.data_preprocessor:
            data_df, _ = self.data_preprocessor.do_process(data_df)
        return self.strategy_obj.generate_signal(data_df)

    def get_required_data_length(self):
        """내부 전략이 요구하는 최소 데이터 길이 반환."""
        if hasattr(self.strategy_obj, 'get_required_data_length'):
            return self.strategy_obj.get_required_data_length()
        return 1


