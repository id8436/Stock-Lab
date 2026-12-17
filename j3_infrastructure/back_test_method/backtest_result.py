"""백테스트 결과의 타입드 view (dataclass).

목적
----
기존 `build_empty_result` / `build_final_result` 가 반환하는 dict 결과 위에
정적 타입 검사 + IDE 자동완성을 얹기 위한 **읽기 전용 view**.

호환성 정책
-----------
- 기존 dict 반환 시그니처는 **변경 없음**. 호출자는 그대로 dict 사용 가능.
- 새 코드는 `BacktestResult.from_dict(result)` 로 dataclass 인스턴스 획득 →
  `result.win_rate`, `result.per_account['acc'].win_rate` 등 속성 접근.
- dataclass 인스턴스는 `as_dict()` 로 다시 plain dict 화 가능 (JSON 직렬화 등).

향후 마이그레이션
-----------------
1. (현재) dict 빌더 + dataclass view 병존.
2. 호출자들이 점진적으로 `from_dict()` view 로 전환.
3. 모든 호출자 전환 완료 후 빌더 내부를 dataclass 직접 반환 + `__getitem__` 호환층으로 교체.

스키마는 [result_builder.py](result_builder.py) 상단 docstring 이 SSOT.
키 추가/제거 시 두 파일 동기화 필수.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, asdict
from typing import Any, Dict, List, Mapping, Optional


# ----------------------------------------------------------------------
# Per-account
# ----------------------------------------------------------------------

@dataclass
class PerAccountResult:
    """계좌 단위 결과 (build_per_account 의 한 entry)."""

    market: str
    payment_currency: str
    initial: float
    final_cash: float
    unrealized: float
    final: float
    return_: float  # 'return' is a Python keyword
    trades: int
    win_rate: float
    avg_profit: float
    total_fees: float
    open_positions: int
    max_holdings: Optional[int] = None
    buy_watch_tickers: List[str] = field(default_factory=list)
    sell_watch_tickers: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> 'PerAccountResult':
        return cls(
            market=d['market'],
            payment_currency=d['payment_currency'],
            initial=float(d['initial']),
            final_cash=float(d['final_cash']),
            unrealized=float(d['unrealized']),
            final=float(d['final']),
            return_=float(d.get('return', 0.0)),
            trades=int(d.get('trades', 0)),
            win_rate=float(d.get('win_rate', 0.0)),
            avg_profit=float(d.get('avg_profit', 0.0)),
            total_fees=float(d.get('total_fees', 0.0)),
            open_positions=int(d.get('open_positions', 0)),
            max_holdings=d.get('max_holdings'),
            buy_watch_tickers=list(d.get('buy_watch_tickers') or []),
            sell_watch_tickers=list(d.get('sell_watch_tickers') or []),
        )

    def as_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d['return'] = d.pop('return_')
        return d


# ----------------------------------------------------------------------
# By-currency
# ----------------------------------------------------------------------

@dataclass
class ByCurrency:
    """통화별 합계 5종 (각 dict 의 key 는 통화 코드)."""

    total_init: Dict[str, float] = field(default_factory=dict)
    total_final: Dict[str, float] = field(default_factory=dict)
    total_unrealized: Dict[str, float] = field(default_factory=dict)
    total_final_with_unrealized: Dict[str, float] = field(default_factory=dict)
    total_return: Dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> 'ByCurrency':
        return cls(
            total_init=dict(d.get('total_init', {})),
            total_final=dict(d.get('total_final', {})),
            total_unrealized=dict(d.get('total_unrealized', {})),
            total_final_with_unrealized=dict(d.get('total_final_with_unrealized', {})),
            total_return=dict(d.get('total_return', {})),
        )

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ----------------------------------------------------------------------
# Top-level
# ----------------------------------------------------------------------

@dataclass
class BacktestResult:
    """sequential / walk_forward 양쪽이 공유하는 결과 view."""

    total_init: float
    total_final: float
    total_unrealized: float
    total_final_with_unrealized: float
    total_return: float
    mixed_currency: bool
    total_fees: float
    open_positions: int
    win_rate: float
    avg_profit: float
    window_size: int
    per_account: Dict[str, PerAccountResult] = field(default_factory=dict)
    by_currency: ByCurrency = field(default_factory=ByCurrency)
    trades: List[Dict[str, Any]] = field(default_factory=list)
    portfolio_history: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> 'BacktestResult':
        per_account_raw = d.get('per_account', {}) or {}
        per_account = {
            name: PerAccountResult.from_dict(info)
            for name, info in per_account_raw.items()
        }
        return cls(
            total_init=float(d.get('total_init', 0.0)),
            total_final=float(d.get('total_final', 0.0)),
            total_unrealized=float(d.get('total_unrealized', 0.0)),
            total_final_with_unrealized=float(d.get('total_final_with_unrealized', 0.0)),
            total_return=float(d.get('total_return', 0.0)),
            mixed_currency=bool(d.get('mixed_currency', False)),
            total_fees=float(d.get('total_fees', 0.0)),
            open_positions=int(d.get('open_positions', 0)),
            win_rate=float(d.get('win_rate', 0.0)),
            avg_profit=float(d.get('avg_profit', 0.0)),
            window_size=int(d.get('window_size', 0)),
            per_account=per_account,
            by_currency=ByCurrency.from_dict(d.get('by_currency', {}) or {}),
            trades=list(d.get('trades') or []),
            portfolio_history=list(d.get('portfolio_history') or []),
        )

    def as_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # per_account dict-of-dataclass → dict-of-dict, return_ → return 키 복원
        d['per_account'] = {
            name: pa.as_dict() for name, pa in self.per_account.items()
        }
        return d


# ----------------------------------------------------------------------
# Schema invariant 검증 헬퍼 (smoke 테스트가 사용)
# ----------------------------------------------------------------------

def expected_top_keys() -> set:
    """build_*_result 가 반환해야 하는 dict top-level 키 집합."""
    return {
        'total_init', 'total_final', 'total_unrealized',
        'total_final_with_unrealized', 'total_return',
        'mixed_currency', 'total_fees', 'open_positions',
        'per_account', 'by_currency', 'trades', 'portfolio_history',
        'win_rate', 'avg_profit', 'window_size',
    }


def expected_by_currency_keys() -> set:
    return {f.name for f in fields(ByCurrency)}


def expected_per_account_keys() -> set:
    """build_per_account 가 반환해야 하는 entry 키 집합 ('return_' → 'return' 변환)."""
    return {
        ('return' if f.name == 'return_' else f.name)
        for f in fields(PerAccountResult)
    }

