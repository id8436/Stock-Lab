"""Smoke tests - 빠른 회귀 방어용 경량 검증.

실행 방법:
    python -m tests.smoke              # 전체 실행
    python tests/smoke/__main__.py     # 동일

각 테스트는 3초 이내 종료, 외부 네트워크/실거래 호출 없음.
신규 smoke 추가 시 SMOKE_TESTS 리스트에 등록.
"""
from __future__ import annotations

import sys
import traceback
from typing import Callable, List, Tuple


# ----------------------------------------------------------------------
# Smoke #1: 핵심 패키지 / 심볼 표면 import
# ----------------------------------------------------------------------

def smoke_imports() -> None:
    """주요 모듈/심볼이 ImportError 없이 노출되는지 확인."""
    # j2_strategies
    from j2_strategy import StrategyPipeline, FusedStrategy  # noqa: F401
    from j2_strategy.composition import (  # noqa: F401
        StrategyPipeline as _SP,
        FusedStrategy as _FS,
        resolve_active_option,
        build_active_strategy_class,
    )

    # j3_infrastructure - 백테스트 메서드
    from j3_do_strategies.infrastructure import (  # noqa: F401
        run_backtest_method,
    )
    from j3_do_strategies.infrastructure import (  # noqa: F401
        build_empty_result,
        build_final_result,
    )
    from j3_do_strategies.infrastructure import (  # noqa: F401
        save_backtest_artifacts,
    )

    # j3_infrastructure - 튜닝 헬퍼
    from j3_infrastructure.tuning import (  # noqa: F401
        sanitize_excel_sheet_title,
        make_unique_excel_sheet_title,
        safe_name,
    )
    from j3_do_strategies.infrastructure import (  # noqa: F401
        run_tuning_once,
    )
    from j3_do_strategies.infrastructure import (  # noqa: F401
        build_scope_comparison_rows,
        write_combined_tuning_excel,
    )

    # j5_trading - 실거래 엔진
    from j5_trading.phase01_infrastructure.trading_engine import (  # noqa: F401
        TradingEngine,
    )

    # Deprecated alias 가 완전히 제거됐는지 확인 (남아있으면 fail)
    import j2_strategy
    if hasattr(j2_strategy, 'Strategy_frame'):
        raise AssertionError(
            "Strategy_frame deprecated alias가 j2_strategies 에 남아있습니다. "
            "Top 5 cleanup 회귀."
        )


# ----------------------------------------------------------------------
# Smoke #2: BacktestResult dict 스키마 invariant
# ----------------------------------------------------------------------

EXPECTED_TOP_KEYS = {
    'total_init', 'total_final', 'total_unrealized',
    'total_final_with_unrealized', 'total_return',
    'mixed_currency', 'total_fees', 'open_positions',
    'per_account', 'by_currency', 'trades', 'portfolio_history',
    'win_rate', 'avg_profit', 'window_size',
}

EXPECTED_BY_CURRENCY_KEYS = {
    'total_init', 'total_final', 'total_unrealized',
    'total_final_with_unrealized', 'total_return',
}

EXPECTED_PER_ACCOUNT_KEYS = {
    'market', 'payment_currency', 'max_holdings',
    'buy_watch_tickers', 'sell_watch_tickers',
    'initial', 'final_cash', 'unrealized', 'final', 'return',
    'trades', 'win_rate', 'avg_profit', 'total_fees', 'open_positions',
}


class _DummyBroker:
    payment_currency = 'KRW'

    def __init__(self, cash: float = 1_000_000.0):
        self._cash = cash

    def get_cash(self) -> float:
        return self._cash


def smoke_result_schema() -> None:
    from j3_do_strategies.infrastructure import (
        build_empty_result, build_per_account,
    )
    from j3_do_strategies.infrastructure import (
        BacktestResult, expected_top_keys, expected_by_currency_keys, expected_per_account_keys,
    )

    # ── dataclass 가 노출하는 invariant 가 하드코딩 set 과 동일한지 ──
    if expected_top_keys() != EXPECTED_TOP_KEYS:
        raise AssertionError(
            f"BacktestResult dataclass top keys drift: "
            f"{expected_top_keys() ^ EXPECTED_TOP_KEYS}"
        )
    if expected_by_currency_keys() != EXPECTED_BY_CURRENCY_KEYS:
        raise AssertionError(
            f"ByCurrency dataclass keys drift: "
            f"{expected_by_currency_keys() ^ EXPECTED_BY_CURRENCY_KEYS}"
        )
    if expected_per_account_keys() != EXPECTED_PER_ACCOUNT_KEYS:
        raise AssertionError(
            f"PerAccountResult dataclass keys drift: "
            f"{expected_per_account_keys() ^ EXPECTED_PER_ACCOUNT_KEYS}"
        )

    # ── build_empty_result: 빈 계좌 ────────────────────────────────
    res = build_empty_result(accounts={}, test_brokers={}, window_size=10)
    missing = EXPECTED_TOP_KEYS - set(res.keys())
    if missing:
        raise AssertionError(f"build_empty_result 누락 키: {missing}")
    by_ccy_missing = EXPECTED_BY_CURRENCY_KEYS - set(res['by_currency'].keys())
    if by_ccy_missing:
        raise AssertionError(f"by_currency 누락 키: {by_ccy_missing}")
    if res['window_size'] != 10:
        raise AssertionError(f"window_size 미반영: {res['window_size']}")

    # ── build_empty_result: 단일 계좌 + 더미 broker ───────────────
    accounts = {
        'acc1': {
            'budget': 1_000_000.0,
            'market': 'KIS',
            'payment_currency': 'KRW',
            'max_holdings': 5,
            'buy_watch_tickers': ['005930'],
        }
    }
    brokers = {'acc1': _DummyBroker(cash=1_000_000.0)}
    res2 = build_empty_result(accounts=accounts, test_brokers=brokers, window_size=20)
    if res2['total_init'] != 1_000_000.0:
        raise AssertionError(f"total_init mismatch: {res2['total_init']}")
    if res2['by_currency']['total_init'].get('KRW') != 1_000_000.0:
        raise AssertionError("by_currency.total_init['KRW'] 누락")

    # ── build_per_account 스키마 ──────────────────────────────────
    per_acc = build_per_account(
        accounts=accounts,
        test_brokers=brokers,
        holdings={},
        trades=[],
        last_close_fn=lambda m, t: 0.0,
    )
    if 'acc1' not in per_acc:
        raise AssertionError("per_account 에 acc1 없음")
    pa_missing = EXPECTED_PER_ACCOUNT_KEYS - set(per_acc['acc1'].keys())
    if pa_missing:
        raise AssertionError(f"per_account['acc1'] 누락 키: {pa_missing}")

    # ── BacktestResult.from_dict / as_dict round-trip ──
    bt = BacktestResult.from_dict(res2)
    if bt.total_init != 1_000_000.0 or bt.window_size != 20:
        raise AssertionError(f"BacktestResult from_dict mismatch: {bt}")
    round_trip = bt.as_dict()
    if set(round_trip.keys()) != EXPECTED_TOP_KEYS:
        raise AssertionError(
            f"BacktestResult.as_dict() top keys mismatch: "
            f"{set(round_trip.keys()) ^ EXPECTED_TOP_KEYS}"
        )


# ----------------------------------------------------------------------
# Smoke #3: FusedStrategy 동적 키 분배
# ----------------------------------------------------------------------

def smoke_fused_strategy_keys() -> None:
    """FusedStrategy 가 새 전략 클래스의 PARAM_KEYS / __init__ 시그니처를 자동 분배하는지 확인."""
    from j2_strategy.composition.fused_strategy import FusedStrategy
    from j2_strategy.decision.base import StrategyBase, create_hold_signal

    class StratA(StrategyBase):
        PARAM_KEYS = ('alpha', 'beta')

        def __init__(self, alpha: float = 1.0, beta: float = 2.0, **_):
            super().__init__(name='StratA')
            self.alpha = alpha
            self.beta = beta

        def generate_signal(self, data_df):
            return create_hold_signal(reason='A')

    class StratB(StrategyBase):
        def __init__(self, gamma: float = 0.0, delta: float = 0.0, **_):
            super().__init__(name='StratB')
            self.gamma = gamma
            self.delta = delta

        def generate_signal(self, data_df):
            return create_hold_signal(reason='B')

    fused = FusedStrategy(
        strategy_1_cls=StratA,
        strategy_2_cls=StratB,
        alpha=10.0, beta=20.0,
        gamma=30.0, delta=40.0,
        mode='WEIGHTED',
        weights=[0.5, 0.5],
        confidence_threshold=0.3,
    )
    # FusedStrategy 는 strategy_1/2 를 StrategyPipeline 으로 wrap; 실제 전략은 .strategy_obj
    s1 = fused.strategy_1.strategy_obj
    s2 = fused.strategy_2.strategy_obj

    if (s1.alpha, s1.beta) != (10.0, 20.0):
        raise AssertionError(f"StratA 키 분배 실패: alpha={s1.alpha}, beta={s1.beta}")
    if (s2.gamma, s2.delta) != (30.0, 40.0):
        raise AssertionError(f"StratB 키 분배 실패: gamma={s2.gamma}, delta={s2.delta}")
    # cross-leak 확인: StratA 가 gamma 를 받지 않았는지
    if hasattr(s1, 'gamma') and getattr(s1, 'gamma', None) == 30.0:
        raise AssertionError("Cross-leak: StratA 가 StratB 의 gamma 를 받음")


# ----------------------------------------------------------------------
# Runner
# ----------------------------------------------------------------------

SMOKE_TESTS: List[Tuple[str, Callable[[], None]]] = [
    ('imports', smoke_imports),
    ('result_schema', smoke_result_schema),
    ('fused_strategy_keys', smoke_fused_strategy_keys),
    ('artifacts_e2e', None),  # 아래 정의 후 교체
    ('broker_resolver', None),  # 아래 정의 후 교체
]


# ----------------------------------------------------------------------
# Smoke #4: save_backtest_artifacts E2E (HTML/CSV/manifest 생성)
# ----------------------------------------------------------------------

def smoke_artifacts_e2e() -> None:
    import tempfile
    import pandas as pd
    from j3_do_strategies.infrastructure import save_backtest_artifacts
    from j3_do_strategies.infrastructure import build_empty_result

    accounts = {
        'acc1': {
            'budget': 1_000_000.0,
            'market': 'KIS',
            'payment_currency': 'KRW',
            'buy_watch_tickers': ['005930'],
        }
    }
    result = build_empty_result(accounts, {'acc1': _DummyBroker()}, window_size=10)

    idx = pd.date_range('2024-01-01', periods=5, freq='1h')
    price_df = pd.DataFrame(
        {'Open': [100] * 5, 'High': [101] * 5, 'Low': [99] * 5,
         'Close': [100] * 5, 'Volume': [10] * 5},
        index=idx,
    )
    all_data = {('KIS', '005930'): price_df}

    with tempfile.TemporaryDirectory() as td:
        out = save_backtest_artifacts(all_data, result, td, auto_open=False)
        required = {'output_dir', 'report_html', 'latest_manifest', 'per_account_report_html'}
        missing = required - set(out.keys())
        if missing:
            raise AssertionError(f"save_backtest_artifacts 반환 누락 키: {missing}")


# 위에서 None 으로 등록한 placeholder 를 실제 함수로 교체
SMOKE_TESTS = [
    (name, smoke_artifacts_e2e if name == 'artifacts_e2e' else fn)
    for name, fn in SMOKE_TESTS
]


# ----------------------------------------------------------------------
# Smoke #5: broker_resolver 가 TradingEngine 의 헬퍼와 결과 동치
# ----------------------------------------------------------------------

def smoke_broker_resolver() -> None:
    import pandas as pd
    from j5_trading.phase01_infrastructure import broker_resolver as br
    from j5_trading.phase01_infrastructure.trading_engine import TradingEngine

    # 순수 헬퍼 동치
    assert br.to_float('1,234.5') == 1234.5
    assert br.to_float(None, 7.0) == 7.0
    df = pd.DataFrame({'A': [1], 'B': [2]})
    assert br.get_first_existing_column(df, ['X', 'B', 'A']) == 'B'

    # TradingEngine 의 static 메서드와 결과 동치 (위임 마이그레이션의 안전망)
    if TradingEngine._to_float('1,234.5') != br.to_float('1,234.5'):
        raise AssertionError('to_float 동치 깨짐')
    if TradingEngine._get_first_existing_column(df, ['X', 'B']) != br.get_first_existing_column(df, ['X', 'B']):
        raise AssertionError('get_first_existing_column 동치 깨짐')

    # 잔고 파싱
    bal = pd.DataFrame({'종목코드': ['A', 'B', 'C'], '사용가능': ['100', '0', '50']})
    assets = br.build_assets_from_balance(bal, 'KRW')
    if assets != {'A': 100.0, 'C': 50.0, 'KRW': 0.0}:
        raise AssertionError(f'build_assets_from_balance mismatch: {assets}')
    if br.find_balance_qty(bal, 'C') != 50.0:
        raise AssertionError('find_balance_qty(C) != 50')

    # Config 조회
    class _Cfg:
        PAYMENT_CURRENCY = 'KRW'
        MARKET_PROFILES = {'NAS': {'payment_currency': 'USD'}}
        MARKET_PAYMENT_CURRENCY = {'BIT': 'KRW'}

    if br.get_payment_currency(_Cfg, 'NAS') != 'USD':
        raise AssertionError('get_payment_currency(NAS) != USD')
    if br.get_payment_currency(_Cfg, 'BIT') != 'KRW':
        raise AssertionError('get_payment_currency(BIT) != KRW')
    if br.get_payment_currency(_Cfg, 'UNKNOWN') != 'KRW':
        raise AssertionError('get_payment_currency(UNKNOWN) fallback != KRW')


SMOKE_TESTS = [
    (name, smoke_broker_resolver if name == 'broker_resolver' else fn)
    for name, fn in SMOKE_TESTS
]


# ----------------------------------------------------------------------
# Smoke #6: TradingEngine 컴포넌트 통합 — 위임 체인 검증
# ----------------------------------------------------------------------

def smoke_trading_engine_components() -> None:
    """TradingEngine 이 ShadowManager / OrderRouter / broker_resolver 를
    올바르게 보유하고 wrapper 메서드가 컴포넌트로 위임하는지 확인.
    실거래 호출(broker_match) 없이 config mock 으로만 검증."""
    import tempfile
    import pandas as pd
    from j5_trading.phase01_infrastructure.shadow_manager import ShadowManager
    from j5_trading.phase01_infrastructure.order_router import OrderRouter
    from j5_trading.phase01_infrastructure.trading_engine import TradingEngine

    _tmpdir = tempfile.mkdtemp()

    class _Cfg:
        VERBOSE = False
        LOG_TO_FILE = False
        ENABLE_SHADOW_TEST_ENGINE = False
        PAYMENT_CURRENCY = 'KRW'
        MARKET_PROFILES = {}
        MARKET_PAYMENT_CURRENCY = {}
        STRATEGY_PARAMS = {}
        MAX_HOLDINGS = 5
        MAX_TRADES_PER_DAY = 10
        MAX_DAILY_LOSS = 1_000_000
        MAX_ORDER_AMOUNT = 100_000
        CANDLES_COUNT = 60
        INTERVAL = '1m'
        tickers_block = {}
        AUTO_LIMIT_SELL = False
        LOG_DIR = _tmpdir

        @staticmethod
        def broker_match(market):
            return None

    engine = TradingEngine(_Cfg)

    # 컴포넌트 타입 확인
    if not isinstance(engine.shadow, ShadowManager):
        raise AssertionError('engine.shadow is not ShadowManager')
    if not isinstance(engine.order_router, OrderRouter):
        raise AssertionError('engine.order_router is not OrderRouter')

    # Shadow enabled=False 확인
    if engine._is_shadow_enabled():
        raise AssertionError('shadow enabled should be False')

    # broker_resolver 위임 체인
    df = pd.DataFrame({'A': [1]})
    assert engine._to_float('1,234') == 1234.0
    assert engine._get_first_existing_column(df, ['X', 'A']) == 'A'
    assert engine._get_payment_currency('KIS') == 'KRW'
    assert engine._get_market_profile('KIS') == {}

    # 잔고 파싱 wrapper
    bal = pd.DataFrame({'종목코드': ['X'], '사용가능': ['77.5']})
    assert engine._find_balance_qty(bal, 'X') == 77.5
    assets = engine._build_shadow_assets_from_balance(bal, 'KRW')
    assert assets == {'X': 77.5, 'KRW': 0.0}

    # shadow_trade_log property
    engine.shadow_trade_log = [1, 2]
    assert engine.shadow.trade_log == [1, 2]
    assert engine.shadow_trade_log == [1, 2]

    # _get_current_holdings: empty config, should return []
    result = engine._get_current_holdings()
    assert isinstance(result, list)

    # filter_signals: empty input -> empty output
    assert engine.filter_signals([]) == []

    # generate_signals: empty market_data -> empty signals
    # (STRATEGY_PARAMS={}, no strategy class)
    class _CfgWithLogic(_Cfg):
        LOG_DIR = _tmpdir
        STRATEGY_LOGIC = staticmethod(lambda df, **kw: (None, 0, 0))

    engine2 = TradingEngine(_CfgWithLogic)
    sigs = engine2.generate_signals({})
    assert sigs == []


SMOKE_TESTS.append(('trading_engine_components', smoke_trading_engine_components))


def run_all() -> int:
    print('=' * 60)
    print('SMOKE TESTS')
    print('=' * 60)
    failed: List[str] = []
    for name, fn in SMOKE_TESTS:
        try:
            fn()
            print(f'  [OK]   {name}')
        except Exception as e:
            failed.append(name)
            print(f'  [FAIL] {name}: {type(e).__name__}: {e}')
            traceback.print_exc()
    print('-' * 60)
    if failed:
        print(f'FAILED: {len(failed)}/{len(SMOKE_TESTS)} -> {failed}')
        return 1
    print(f'PASSED: {len(SMOKE_TESTS)}/{len(SMOKE_TESTS)}')
    return 0


if __name__ == '__main__':
    sys.exit(run_all())










