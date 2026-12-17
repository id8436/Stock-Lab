# 리팩토링 진행 보고서 (Phase 2 완료)

작성일: 2026-04-30

## Phase 2 결과 요약

| 항목 | 상태 | 효과 |
|---|---|---|
| B-7: Strategy_frame 정리 | OK | deprecation 주석 추가 (호환성 유지) |
| B-9: FusedStrategy 동적 키 분배 | OK | 새 전략 추가 시 하드코딩 키 수정 불필요 |
| B-2: backtest_artifacts.py (632줄) 가독성 | OK | 인덱스 docstring + 7개 섹션 헤더 추가 |
| B-5: step02_run_tuning.py (367줄) 슬림화 | OK | **177줄로 52% 감소**, helpers를 phase01로 |
| A-5: TradingEngine (992줄) 분해 | DEFER | PowerShell 인코딩 사고로 파일 손상, **PyCharm Local History로 복구 필요** |

## 1. FusedStrategy 동적 키 분배

### Before
```python
class FusedStrategy:
    _STRATEGY_1_KEYS = {'ema_short', 'ema_long', 'signal_period', 'lookback', 'attenuation'}
    _STRATEGY_2_KEYS = {'interval', 'recent_check_interval', 'weight', 'target_price_ratio'}
    # 새 전략 추가 시마다 이 set을 손으로 수정해야 함
```

### After
```python
def _resolve_param_keys(strategy_cls) -> Set[str]:
    # 1순위: cls.PARAM_KEYS (전략이 명시 노출)
    # 2순위: inspect.signature(cls.__init__) 자동 추출
    ...

class FusedStrategy:
    def __init__(self, *, strategy_1_cls, strategy_2_cls, **params):
        s1_keys = _resolve_param_keys(strategy_1_cls)
        s2_keys = _resolve_param_keys(strategy_2_cls)
        # 자동 분배
```

**효과**: 새 전략을 plug-and-play로 교체 가능.

## 2. step02_run_tuning.py 슬림화 (367줄 -> 177줄)

### Phase01에 추가된 헬퍼 (재사용 가능)

| 파일 | 역할 |
|---|---|
| `tuning/excel_utils.py` | safe_name, sanitize_excel_sheet_title, make_unique_excel_sheet_title |
| `tuning/scope_runner.py` | run_tuning_once - 단일 스코프 튜닝 1회 실행 |
| `tuning/tuning_report.py` | build_scope_comparison_rows + write_combined_tuning_excel |

### 새 step02 main() 흐름 (4단계로 명확)
```python
def main():
    # 1. 스코프별 튜닝 (global + 옵션: 계좌별)
    scope_results = []
    scope_results.append(run_tuning_once(scope_label='global', ...))
    if ENABLE_PER_ACCOUNT_TUNING:
        for acc_name in accounts:
            scope_results.append(run_tuning_once(scope_label=f'account:{acc_name}', ...))

    # 2. 비교 rows + HTML + Excel
    comparison_rows = build_scope_comparison_rows(...)
    write_combined_tuning_excel(xlsx_path, scope_results, comparison_rows)

    # 3. (optuna면) 통합 시각화 리포트
    if tuning_method == 'optuna':
        build_combined_optuna_report(...)

    # 4. global best 최종 백테스트
    run_best_backtest(global_scope['best_params'], ...)
```

## 3. backtest_artifacts.py (632줄) 인덱스화

분해는 risk가 너무 컸기에, **상단 함수 인덱스 docstring + 7개 섹션 헤더 주석**만 추가했습니다.
파일은 그대로지만 AI/사람 모두 navigate 비용이 크게 줄었습니다.

```
[Section 1] 포맷터 (텍스트/숫자 표시용)
[Section 2] DataFrame 정규화
[Section 3] Plotly Figure 빌더
[Section 4] 메트릭/필터 헬퍼
[Section 5] HTML 부분 빌더 (조각)
[Section 6] HTML 리포트 통합 빌더
[Section 7] 메인 진입점 (외부 export)
```

## 4. trading_engine.py 인코딩 사고 (역사 기록, 복구 완료)

### 사건
TradingEngine(992줄)에 동일한 섹션 헤더를 PowerShell 스크립트로 추가하려 했는데,
**PowerShell이 한국어 Windows에서 UTF-8 파일을 cp949로 잘못 읽고 다시 UTF-8로 저장**하는 round-trip 사고가 발생했습니다.

- 약 1062개 한글 문자가 ASCII '?' 로 손실 (자동 복구 불가)
- 다행히 .pyc는 멀쩡 + PyCharm 2025.2 LocalHistory에 정상 버전 존재 가능성 높음

### 현재 상태 (2026-05-01)
복구가 완료되어 `j5_trading/phase01_infrastructure/trading_engine.py`가 정식 소스입니다.
브로커 조회, shadow 거래, 주문 실행, 리밸런싱 일부 책임은 별도 컴포넌트로 분리했습니다.
사고 당시의 상세 기록은 [`TRADING_ENGINE_RECOVERY.md`](TRADING_ENGINE_RECOVERY.md)에 보존합니다.

### 재발 방지 (이미 적용)
- 한글 포함 .py 편집은 반드시 Python의 atomic write 사용
- PowerShell `Get-Content / Set-Content` 사용 금지

## 5. 통합 검증

```
[1/5] FusedStrategy + Strategy_frame alias OK
[2/5] FusedStrategy 동적 키 분배 OK
[3/5] tuning helpers (run_tuning_once, build_scope_comparison_rows, write_combined_tuning_excel) OK
[4/5] backtest_method export OK
[5/5] step04 path OK
=== ALL PHASE 2 CHECKS PASSED ===
```

## 변경 파일 목록 (Phase 2)

### 신규
- j3_back_test/phase01_infrastructure/tuning/excel_utils.py
- j3_back_test/phase01_infrastructure/tuning/scope_runner.py
- j3_back_test/phase01_infrastructure/tuning/tuning_report.py
- docs/history/TRADING_ENGINE_RECOVERY.md (복구 완료 및 사고 기록)
- REFACTORING_PHASE2_REPORT.md (이 문서)

### 수정
- j2_strategy/composition/fused_strategy.py (동적 키 분배)
- j2_strategy/composition/strategy_pipeline.py (deprecation 주석)
- j3_back_test/phase01_infrastructure/back_test_method/backtest_artifacts.py (섹션 인덱스)
- j3_back_test/phase01_infrastructure/tuning/__init__.py (export 갱신)
- j3_back_test/phase04_tuning/example/step02_run_tuning.py (367 -> 177줄)

### 당시 손상 (이후 복구됨)
- j5_trading/phase01_infrastructure/trading_engine.py -> 복구 완료 (2026-05-01)

## Phase 1 + Phase 2 누적 효과

| 지표 | 변경 |
|---|---|
| WFO 결정적 버그 | 4건 모두 수정 |
| 결과 dict 빌드 중복 | 3곳 -> 0곳 |
| _resolve_backtest_method 중복 정의 | 2곳 -> 0곳 (공용 디스패처) |
| step04 라인 수 | 142 -> ~120 (-15%) |
| step02_run_tuning 라인 수 | 367 -> 177 (-52%) |
| sequential_backtest 라인 수 | 404 -> ~280 (책임 분해) |
| FusedStrategy 새 전략 추가 비용 | 클래스 수정 필요 -> 자동 |
| 신규 phase01 헬퍼 모듈 | 8개 |

## Phase 3 후보 (남은 작업)

1. [X] **TradingEngine 복구** + 컴포넌트 분해 (2026-05-01 완료)
2. **C-8 BacktestResult dataclass** 도입
   - 현재 dict 스키마는 잘 통일됐으니, dataclass로 typing 도입 가능
3. **backtest_artifacts.py 실제 분리** (visualization/ 디렉토리)
   - 인덱스화로 충분하면 보류 가능
