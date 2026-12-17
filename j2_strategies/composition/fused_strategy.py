"""
다중 전략 조합(Fused) 전략.

여러 전략을 묶어 하나의 전략처럼 사용할 수 있도록 조합 로직과
포지션 사이징을 함께 제공한다.

파라미터 분배 규칙
------------------
FusedStrategy 는 단일 dict ``params`` 를 받아 다음 4 그룹으로 자동 분류한다:

    1. strategy_1_cls 의 ``__init__`` 시그니처에 있는 키
       (또는 strategy_1_cls.PARAM_KEYS 가 정의돼 있으면 그 집합)
    2. strategy_2_cls 의 동일 규칙
    3. _FUSION_KEYS  : FusedStrategy 자체가 사용하는 키
    4. _POSITION_SIZING_KEYS : ConfidenceBasedSizer 가 사용하는 키

전략 클래스가 자기 PARAM_KEYS 를 명시 노출하면 가장 우선 사용된다.
없으면 ``inspect.signature`` 로 자동 추출한다.
"""
import inspect
from typing import Optional, Set, Type

from j2_strategy.decision.base.signal import Signal, SignalType
from j2_strategy.position_sizing_strategy.confidence_based import ConfidenceBasedSizer as PositionSizer
from j2_strategy.composition.strategy_pipeline import StrategyPipeline


def _resolve_param_keys(strategy_cls: Type) -> Set[str]:
	"""전략 클래스의 파라미터 이름 집합을 반환.

	우선순위:
		1. cls.PARAM_KEYS (명시적으로 정의된 set)
		2. cls.__init__ 시그니처의 키 (self, **kwargs 제외)
	"""
	explicit = getattr(strategy_cls, 'PARAM_KEYS', None)
	if explicit:
		return set(explicit)

	try:
		sig = inspect.signature(strategy_cls.__init__)
		return {
			name for name, p in sig.parameters.items()
			if name != 'self' and p.kind not in (inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
		}
	except (TypeError, ValueError):
		return set()


class FusedStrategy:
	"""
	두 전략을 융합하는 클래스.
	구체 전략/전처리기는 외부(step3_1 등)에서 주입받는다.
	"""

	# FusedStrategy 자체 파라미터 (참고용)
	_FUSION_KEYS = {'mode', 'weights', 'confidence_threshold'}
	_POSITION_SIZING_KEYS = {'ps_min_ratio', 'ps_max_ratio', 'ps_confidence_threshold'}

	def __init__(self,
				 *,
				 strategy_1_cls: Type,
				 strategy_2_cls: Type,
				 strategy_1_preprocessor_cls: Optional[Type] = None,
				 strategy_2_preprocessor_cls: Optional[Type] = None,
				 strategy_pipeline_cls: Type[StrategyPipeline] = StrategyPipeline,
				 **params):
		if strategy_1_cls is None or strategy_2_cls is None:
			raise ValueError('strategy_1_cls와 strategy_2_cls는 반드시 필요합니다.')

		# 동적 키 추출 (전략별 PARAM_KEYS 또는 inspect)
		s1_keys = _resolve_param_keys(strategy_1_cls)
		s2_keys = _resolve_param_keys(strategy_2_cls)

		strategy_1_params = {k: v for k, v in params.items() if k in s1_keys}
		strategy_2_params = {k: v for k, v in params.items() if k in s2_keys}

		self.strategy_1 = strategy_pipeline_cls(
			Strategy=strategy_1_cls,
			DataPreprocessor=strategy_1_preprocessor_cls,
			**strategy_1_params,
		)
		self.strategy_2 = strategy_pipeline_cls(
			Strategy=strategy_2_cls,
			DataPreprocessor=strategy_2_preprocessor_cls,
			**strategy_2_params,
		)

		self.mode = params.get('mode', 'WEIGHTED')
		self.weights = params.get('weights', [0.5, 0.5])
		self.confidence_threshold = params.get('confidence_threshold', 0.3)

		self.position_sizer = PositionSizer(**{
			'min_ratio': params.get('ps_min_ratio', 0.01),
			'max_ratio': params.get('ps_max_ratio', 0.1),
			'confidence_threshold': params.get('ps_confidence_threshold', 0.3),
		})

	def do_process(self, data_df):
		sig1 = self.strategy_1.do_process(data_df)
		sig2 = self.strategy_2.do_process(data_df)

		buy_flags = [sig1.is_buy(), sig2.is_buy()]
		confidences = [sig1.confidence, sig2.confidence]

		if self.mode == 'AND':
			is_buy = all(buy_flags)
			combined_confidence = min(confidences) if is_buy else 0.0
			reason = (
				f"[AND] 두 전략 모두 동의 (S1: {confidences[0]:.2f}, S2: {confidences[1]:.2f})"
				if is_buy else
				f"[AND] 동의 실패 - S1={'BUY' if buy_flags[0] else 'HOLD'}, S2={'BUY' if buy_flags[1] else 'HOLD'}"
			)
		elif self.mode == 'OR':
			is_buy = any(buy_flags)
			combined_confidence = max(confidences) if is_buy else 0.0
			reason = (
				f"[OR] BUY 감지 - S1={'BUY' if buy_flags[0] else 'HOLD'}, S2={'BUY' if buy_flags[1] else 'HOLD'}"
				if is_buy else
				f"[OR] 두 전략 모두 HOLD"
			)
		elif self.mode == 'WEIGHTED':
			w1, w2 = self.weights[0], self.weights[1]
			weighted_conf = (
				(confidences[0] * w1 if buy_flags[0] else 0.0) +
				(confidences[1] * w2 if buy_flags[1] else 0.0)
			)
			is_buy = weighted_conf >= self.confidence_threshold
			combined_confidence = weighted_conf
			reason = (
				f"[WEIGHTED] 신뢰도 {weighted_conf:.3f} >= {self.confidence_threshold} → BUY"
				if is_buy else
				f"[WEIGHTED] 신뢰도 {weighted_conf:.3f} < {self.confidence_threshold} → HOLD"
			)
		else:
			raise ValueError(f"지원하지 않는 mode: '{self.mode}'")

		return Signal(
			signal_type=SignalType.BUY if is_buy else SignalType.HOLD,
			confidence=round(combined_confidence, 4),
			reason=reason,
			metadata={
				'mode': self.mode,
				'strategy_1': {'signal': sig1.signal_type.value, 'confidence': sig1.confidence},
				'strategy_2': {'signal': sig2.signal_type.value, 'confidence': sig2.confidence},
			}
		)

	def calculate_position(self, signal, available_cash, current_price):
		return self.position_sizer.calculate(
			signal_confidence=signal.confidence,
			available_cash=available_cash,
			current_price=current_price,
		)

	def get_required_data_length(self) -> int:
		return max(
			self.strategy_1.get_required_data_length(),
			self.strategy_2.get_required_data_length(),
		)
