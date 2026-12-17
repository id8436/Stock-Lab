"""전략 선택/조합 옵션 해석 공용 유틸."""

from j2_strategy.composition.fused_strategy import FusedStrategy


def resolve_active_option(active_option, strategy_options):
    """ACTIVE_OPTION 유효성을 검사하고 옵션 dict를 반환한다."""
    if active_option not in strategy_options:
        raise ValueError(
            f"지원하지 않는 ACTIVE_OPTION: {active_option}. "
            f"가능 옵션: {list(strategy_options.keys())}"
        )
    return strategy_options[active_option]


def _infer_kind(option):
    if "kind" in option:
        return option["kind"]
    if "strategy_cls" in option:
        return "single"
    return "fused"


def build_active_strategy_class(active_option, strategy_options, fused_base_cls=FusedStrategy):
    """ACTIVE_OPTION에 맞는 전략 클래스를 생성/반환한다."""
    option = resolve_active_option(active_option, strategy_options)
    kind = _infer_kind(option)

    if kind == "single":
        return option["strategy_cls"]

    if kind == "fused":
        class ActiveFusedStrategy(fused_base_cls):
            def __init__(self, **params):
                super().__init__(
                    strategy_1_cls=option["strategy_1_cls"],
                    strategy_2_cls=option["strategy_2_cls"],
                    strategy_1_preprocessor_cls=option.get("strategy_1_preprocessor_cls"),
                    strategy_2_preprocessor_cls=option.get("strategy_2_preprocessor_cls"),
                    **params,
                )

        ActiveFusedStrategy.__name__ = f"Fused_{active_option}"
        return ActiveFusedStrategy

    raise ValueError(f"지원하지 않는 전략 kind: {kind}")

