# j4_tuning → j3_back_test/phase04_tuning 마이그레이션 가이드

> Reference: `AI_SPEC.md` §2.3 (Phase Structure), §9 ChangeLog 1.0.2 (2026-04-17)

구 `j4_tuning/` (현재 폴더명: `j4_tuning(삭제하면 됨)/`)은 **`j3_back_test/phase04_tuning/`으로 흡수 완료**되었으며, 튜닝 유틸리티는 `j3_back_test/phase01_infrastructure/tuning/`에 중앙집중화되었습니다. 이 문서는 외부 참조 코드의 이주 방법과 검증 절차를 정리합니다.

---

## 1) 경로 매핑 / Path Mapping

| 구 경로 (deprecated) | 신 경로 (current) |
|---|---|
| `j4_tuning/phase01_infrastructure/common/*` | `j3_back_test/phase01_infrastructure/tuning/` (유틸별 파일로 분리) |
| `j4_tuning/phase01_infrastructure/tunning_method/optuna_optimizer.py` | `j3_back_test/phase01_infrastructure/tuning/optimizers/optuna_optimizer.py` |
| `j4_tuning/phase01_infrastructure/tunning_method/grid_optimizer.py` | `j3_back_test/phase01_infrastructure/tuning/runners/search_runners.py` (`run_grid`) |
| `j4_tuning/phase01_infrastructure/tunning_method/base_optimizer.py` | `j3_back_test/phase01_infrastructure/tuning/runners/search_runners.py` (`run_search_with_param_iter`) |
| `j4_tuning/phase02_optimization/example/step01_config.py` | `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning/step01_config.py` |
| `j4_tuning/phase02_optimization/example/step02_run_tuning.py` | `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning/step02_run_tuning.py` |
| `j4_tuning/phase02_optimization/example/tuning_results/` | `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning/results/` |

> 구 오타였던 `tunning_method/`는 신 경로에서 `tuning/`으로 정정되었습니다.

---

## 2) 임포트 치환 / Import Replacement

### Before
```python
from j4_tuning.phase01_infrastructure.common import save_sorted_results_csv
from j4_tuning.phase01_infrastructure.tunning_method.optuna_optimizer import build_html_report
from j4_tuning.phase01_infrastructure import GridOptimizer, OptunaOptimizer
```

### After

```python
from j3_do_strategies.infrastructure import save_sorted_results_csv, run_grid, run_optuna
from j3_infrastructure.tuning.optimizers.optuna_optimizer import build_html_report
```

---

## 3) 실행 명령 치환 / Command Replacement

### Before
```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j4_tuning\phase02_optimization\example"
python step02_run_tuning.py
```

### After
```powershell
Set-Location "D:\OneDrive - 원주중학교\for coding computer\coin\j3_back_test\phase04_tuning\example\rebalancing_fixed_tunning"
python step02_run_tuning.py
```

---

## 4) 기능 동등성 체크리스트 / Feature Parity Checklist

| 기능 | 구 j4 | 신 j3/phase04 | 상태 |
|---|---|---|---|
| Optuna 탐색 | ✓ | ✓ | 동일 |
| Grid 탐색 | ✓ | ✓ | 동일 |
| HTML 리포트 (`build_html_report`) | ✓ | ✓ | 동일 |
| CSV 정렬 저장 (`save_sorted_results_csv`) | ✓ | ✓ | 동일 |
| j3 백테스트 흐름 재사용 | 동적 import | 직접 import (`phase02_backtest`) | 개선 |
| `latest_manifest.json` 산출 | — | ✓ | 신규 |

---

## 5) 삭제 절차 / Deletion Procedure

1. 실행 코드에 구 `j4_tuning` import/path가 남지 않았는지 확인합니다. migration/history 문서의 역사적 언급은 유지해도 됩니다.
2. `j3_back_test/phase04_tuning/example/rebalancing_fixed_tunning/step02_run_tuning.py`를 실행하여 해당 예제의 `results/` 산출물을 확인.
3. 이 저장소에는 구 `j4_tuning/` 실행 폴더를 두지 않습니다. 외부 복사본은 참조 여부를 확인한 뒤 별도로 정리합니다.
4. `HUMAN_GUIDE.md` §7, `j5_trading/README.md` 권장 워크플로우 경로 치환 완료 확인.

---

## 6) 롤백 / Rollback

- 삭제 전 반드시 Git 커밋을 분리하여 `revert` 가능하도록 합니다.
- OneDrive 휴지통에서 30일 내 복원 가능합니다.

