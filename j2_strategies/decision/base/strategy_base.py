"""
전략 베이스 클래스
모든 전략은 이 클래스를 상속받아 구현합니다.

=== 전략 작성 가이드 ===

전략 구현 시 반드시 해야 할 것:
    1. StrategyBase를 상속
    2. generate_signal() 구현

선택적으로 할 수 있는 것:
    - DEFAULT_PARAMS / PARAM_SCHEMA 정의 → 파라미터 기본값 & 자동 검증
    - PARAM_MAP 정의 → 최적화 도구(j4)에서 param1, param2로 접근 가능
    - validate_params() 오버라이드 → 복합 조건 검증 (예: short < long)
    - get_required_data_length() 오버라이드 → 필요한 최소 캔들 수


=== 파라미터 전달 방식 (2가지) ===

방식 A: 명시적 __init__ (가독성 우선, IDE 자동완성 지원)
    class MyStrategy(StrategyBase):
        def __init__(self, window=20, threshold=0.02, **kwargs):
            self.window = window
            self.threshold = threshold
            super().__init__(**kwargs)

방식 B: DEFAULT_PARAMS 사용 (간결함 우선, 최적화 도구 친화적)
    class MyStrategy(StrategyBase):
        DEFAULT_PARAMS = {'window': 20, 'threshold': 0.02}
        PARAM_SCHEMA = {'window': {'type': int, 'min': 1, 'max': 200}}
        def __init__(self, **params):
            super().__init__(**params)
            # self.window → __getattr__로 self.params['window'] 자동 접근

두 방식 모두 지원됩니다. 신규 전략은 방식 B 권장.
"""
from abc import ABC, abstractmethod
import pandas as pd
from typing import Dict, Any, Optional
from .signal import Signal, create_hold_signal


class StrategyBase(ABC):
    """
    전략 베이스 클래스.
    모든 전략은 이 클래스를 상속받아 generate_signal()을 구현합니다.
    """

    # ── 서브클래스에서 정의 가능한 클래스 변수들 ──

    # 파라미터 기본값 (방식 B 사용 시)
    DEFAULT_PARAMS: Dict[str, Any] = {}

    # 파라미터 자동 검증 스키마
    # 예: {'window': {'type': int, 'min': 1, 'max': 200}}
    PARAM_SCHEMA: Dict[str, Dict[str, Any]] = {}

    # 최적화 도구용 매핑 (param1 → 실제 이름)
    PARAM_MAP: Dict[str, str] = {}

    # 파라미터 설명 (문서화용, 서브클래스에서 선택적 정의)
    PARAM_DESCRIPTIONS: Dict[str, str] = {}

    def __init__(self, name: str = None, **params):
        self.name = name or self.__class__.__name__

        # param1, param2 → 실제 이름으로 변환 후 DEFAULT_PARAMS와 병합
        resolved = self._resolve_params(params)
        self.params = {**self.DEFAULT_PARAMS, **resolved}

        # 스키마 기반 자동 검증 → 서브클래스 커스텀 검증
        self._validate_with_schema()
        self.validate_params()

    # ── 파라미터 처리 ──────────────────────────────────────

    def _resolve_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """param1→실제이름 매핑. 이미 실제 이름이면 그대로 통과."""
        return {
            self.PARAM_MAP.get(k, k): v
            for k, v in params.items()
        }

    def _validate_with_schema(self):
        """PARAM_SCHEMA 기반 타입·범위 자동 검증."""
        for key, schema in self.PARAM_SCHEMA.items():
            if key not in self.params:
                continue
            value = self.params[key]

            # 타입 체크
            if 'type' in schema:
                expected = schema['type']
                if not isinstance(value, expected if isinstance(expected, tuple) else (expected,)):
                    if isinstance(expected, tuple):
                        type_names = ' 또는 '.join(t.__name__ for t in expected)
                    else:
                        type_names = expected.__name__
                    raise TypeError(
                        f"파라미터 '{key}'는 {type_names} 타입이어야 합니다. "
                        f"현재: {type(value).__name__}"
                    )

            # None 값은 범위 체크 생략 (Optional 파라미터, 예: stop_loss=None)
            if value is None:
                continue

            # 범위 체크
            if 'min' in schema and value < schema['min']:
                raise ValueError(f"파라미터 '{key}'는 {schema['min']} 이상이어야 합니다. 현재: {value}")
            if 'max' in schema and value > schema['max']:
                raise ValueError(f"파라미터 '{key}'는 {schema['max']} 이하여야 합니다. 현재: {value}")

    def __getattr__(self, name: str):
        """self.params에 있는 값을 self.xxx로 직접 접근 가능하게 합니다."""
        if 'params' in self.__dict__ and name in self.params:
            return self.params[name]
        raise AttributeError(f"'{self.__class__.__name__}' 객체에 '{name}' 속성이 없습니다")

    # ── 서브클래스에서 오버라이드 ────────────────────────

    @abstractmethod
    def generate_signal(self, data_df: pd.DataFrame,
                       restore_info: Optional[Dict[str, Any]] = None) -> Signal:
        """
        가격 데이터를 기반으로 거래 신호를 생성합니다.

        Args:
            data_df: OHLCV 데이터프레임 (컬럼: Open, High, Low, Close, Volume)
            restore_info: 이전 상태 정보 (선택사항)

        Returns:
            Signal: 거래 신호 객체
        """
        pass

    def validate_params(self):
        """파라미터 검증. 서브클래스에서 오버라이드하여 복합 조건을 검증합니다."""
        pass

    def get_required_data_length(self) -> int:
        """전략 실행에 필요한 최소 캔들 개수. 서브클래스에서 오버라이드 권장."""
        return 1

    def do_process(self, data_df: pd.DataFrame) -> Signal:
        """파이프라인 호환 인터페이스 - generate_signal을 직접 호출.

        StrategyPipeline 없이 raw 전략을 run_backtest 등에 바로 전달할 때 사용됩니다.
        StrategyPipeline.do_process는 이 메서드를 오버라이드합니다.
        """
        return self.generate_signal(data_df)

    # ── 유틸리티 ────────────────────────────────────────────

    def get_params(self) -> Dict[str, Any]:
        """전략 파라미터 사본 반환"""
        return self.params.copy()

    def set_param(self, key: str, value: Any):
        """파라미터 설정 (런타임 변경)"""
        self.params[key] = value

    @classmethod
    def get_param_info(cls) -> Dict[str, Dict[str, Any]]:
        """파라미터 이름 목록 반환 (DEFAULT_PARAMS 키 + PARAM_MAP 값)"""
        names = set(cls.DEFAULT_PARAMS.keys())
        names.update(cls.PARAM_MAP.values())
        return {name: cls.PARAM_SCHEMA.get(name, {}) for name in sorted(names)}

    def __str__(self) -> str:
        return f"{self.name}({', '.join(f'{k}={v}' for k, v in self.params.items())})"

    def __repr__(self) -> str:
        return self.__str__()


class SimpleStrategy(StrategyBase):
    """
    함수 기반 전략을 클래스로 래핑하는 헬퍼.

    사용법:
        def my_logic(data_df, restore_info, **params) -> Signal:
            ...
        strategy = SimpleStrategy(my_logic, window=20)
    """

    def __init__(self, strategy_func, name: str = None, **params):
        super().__init__(name=name, **params)
        self.strategy_func = strategy_func

    def generate_signal(self, data_df: pd.DataFrame,
                       restore_info: Optional[Dict[str, Any]] = None) -> Signal:
        try:
            return self.strategy_func(data_df, restore_info, **self.params)
        except Exception as e:
            return create_hold_signal(reason=f"전략 오류 ({self.name}): {e}")


# ── 유틸리티 함수 ──────────────────────────────────────────

def calculate_target_price(current_price: float, ratio: float) -> float:
    """목표가 계산. ratio=0.02 → 2% 상승 목표."""
    return current_price * (1 + ratio)


def calculate_stop_loss(current_price: float, ratio: float) -> float:
    """손절가 계산. ratio=0.02 → 2% 하락 시 손절."""
    return current_price * (1 - ratio)

