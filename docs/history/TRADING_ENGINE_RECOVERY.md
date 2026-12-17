# TradingEngine 인코딩 사고 및 복구 기록

## 사고 요약

Phase 2 리팩토링 중, `trading_engine.py`(992줄)에 **섹션 헤더 주석을 추가하는 PowerShell 스크립트**를 실행했습니다.
PowerShell이 한국어 Windows 시스템에서 UTF-8 파일을 cp949(시스템 ANSI)로 잘못 읽고
다시 UTF-8로 저장하는 과정에서 **약 1062개 한글 문자가 ASCII `?`로 손실**되었습니다.

이는 round-trip 인코딩 손실로, 자동 복구가 **불가능**합니다.

## 복구 상태 (2026-05-01)

복구가 완료되어 현재 정식 소스는 `j5_trading/phase01_infrastructure/trading_engine.py`입니다.
현재 엔진은 `broker_resolver.py`, `shadow_manager.py`, `order_router.py`, `rebalance_manager.py`에
일부 책임을 위임하고, 기존 공개 인터페이스를 유지합니다. 당시의 `.corrupted` 파일 복구 절차는
더 이상 현재 작업 지침으로 사용하지 않습니다.

## 복구 당시 확인 절차 (기록용)

복구 당시 다음 확인 명령을 수행했습니다:

```powershell
# 복구 당시 수행한 컴파일 및 import 확인 명령
Get-ChildItem j5_trading\phase01_infrastructure\trading_engine.py
python -m py_compile j5_trading/phase01_infrastructure/trading_engine.py
python -c "from j5_trading.phase01_infrastructure.trading_engine import TradingEngine; print('OK')"
```

## 재발 방지 (이미 적용됨)

이번 사고의 원인은 **PowerShell `Get-Content`가 한국어 Windows에서 UTF-8을 cp949로 읽음**.
앞으로는 다음 규칙 준수:

- ❌ PowerShell `Get-Content / Set-Content` 로 한글 포함 .py 직접 편집 금지
- ✅ Python 스크립트로 atomic write (`pathlib.Path.write_text(content, encoding='utf-8')`)
- ✅ 또는 PowerShell에서 명시적으로 `[System.IO.File]::ReadAllText($file, [System.Text.Encoding]::UTF8)` 사용

## 참고 파일

이번 Phase 2 작업의 다른 파일들(`fused_strategy.py`, `step02_run_tuning.py`,
`backtest_artifacts.py`, `tuning/*.py`)은 Python atomic write로 작성되었습니다.

작성: 2026-04-30



