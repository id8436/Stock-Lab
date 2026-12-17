# 데이터 전처리기 클래스
import pandas as pd
from abc import ABC, abstractmethod


class DataPreprocessor(ABC):
    """데이터 전처리기의 기본 인터페이스"""

    @abstractmethod
    def do_process(self, data):
        """데이터 전처리 수행"""
        pass

    @abstractmethod
    def restore(self, processed_data):
        """전처리된 데이터를 원래대로 복구"""
        pass
