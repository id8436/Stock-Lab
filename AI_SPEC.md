# AI_SPEC.md

Version: 1.0.3  
Last Updated: 2026-04-17

This document is the single source of truth (SSOT) for AI-assisted coding in this repository.  
이 문서는 이 저장소에서 AI 코딩 작업의 단일 기준 문서(SSOT)입니다.

---

## 0) Normative Keywords / 규범 키워드

- `MUST`: mandatory requirement. Non-compliance is an error.  
  `MUST`: 필수 요구사항. 지키지 않으면 오류로 간주한다.
- `SHOULD`: strongly recommended requirement. Deviations require explicit reason.  
  `SHOULD`: 강력 권장 요구사항. 예외 시 명시적 사유가 필요하다.
- `NEVER`: prohibited behavior.  
  `NEVER`: 금지 행동.

---

## 1) Scope and Authority / 범위와 우선권

- AI agents `MUST` follow this file first for all tasks in this repo.  
  AI 에이전트는 이 저장소의 모든 작업에서 이 파일을 최우선으로 따라야 한다.
- Legacy rule files `SHOULD` be treated as historical references after migration.  
  기존 rule 파일은 통합 이후 참고 자료로 취급하는 것을 권장한다.
- Rule precedence `MUST` be:
  1. Root `AI_SPEC.md`
  2. Module README and explicit interface contracts
  3. Local comments/examples
  
  규칙 우선순위는 반드시 다음 순서를 따른다:
  1. 루트 `AI_SPEC.md`
  2. 모듈 README 및 명시된 인터페이스 계약
  3. 로컬 주석/예제
- If KR/EN statements diverge, maintainers `MUST` update both immediately in one change.  
  한글/영문 문구가 충돌하면 관리자는 한 번의 변경으로 즉시 동기화해야 한다.

---

## 2) Repository Layer Responsibilities / 저장소 계층 책임

### 2.1 j1_data_pipeline

- Broker implementation `MUST` be exposed as each module's `client.py`.  
  브로커 구현은 각 모듈의 `client.py`로 노출해야 한다.
- Broker classes `MUST` inherit `BrokerBase`.
  브로커 클래스는 `BrokerBase`를 상속해야 한다.
- Market data outputs `MUST` use pandas `DataFrame` where applicable.  
  시장 데이터 출력은 가능한 경우 pandas `DataFrame`을 사용해야 한다.

### 2.2 j2_strategy

- Every strategy `MUST` follow `StrategyBase` contract and implement `generate_signal(...)`.  
  모든 전략은 `StrategyBase` 계약을 따르고 `generate_signal(...)`을 구현해야 한다.
- Strategy output `MUST` be a `Signal` object; raw `bool`/tuple return is not allowed.  
  전략 출력은 반드시 `Signal` 객체여야 하며, `bool`/tuple 반환은 허용하지 않는다.
- File naming `SHOULD` use widely accepted strategy names.  
  파일명은 널리 통용되는 전략명 사용을 권장한다.

### 2.3 j3_back_test

- DB logic interfaces `MUST` accept/configure these core values explicitly:
  `ticker_list`, `start_time`, `end_time`, `db_client`, `broker_match`.  
  DB 로직 인터페이스는 다음 핵심 값을 명시적으로 받아/설정해야 한다:
  `ticker_list`, `start_time`, `end_time`, `db_client`, `broker_match`.
- Storage path/behavior `MUST` be determined through `db_client` abstraction.  
  저장 방식 결정은 반드시 `db_client` 추상화를 통해 이루어져야 한다.

### 2.3 j3_back_test (Updated: Phase Structure)

- Phase structure `MUST` follow sequential order:
  `phase01_infrastructure` (공유 기반) → `phase02_backtest` (실행) → `phase03_analysis` (분석) → `phase04_tuning` (최적화).  
  페이즈 구조는 반드시 순차적 순서를 따른다:
  `phase01_infrastructure` (공유 기반) → `phase02_backtest` (실행) → `phase03_analysis` (분석) → `phase04_tuning` (최적화).
- Tuning utilities `MUST` be centralized in `phase01_infrastructure/tuning/` for repository-wide reuse.  
  튜닝 유틸리티는 저장소 전역 재사용을 위해 반드시 `phase01_infrastructure/tuning/`에서 중앙집중식 관리된다.

### 2.4 j5_trading (Future)

- Trading/execution modules `MUST` consume strategy and broker contracts without redefining core semantics.  
  거래/실행 모듈은 전략/브로커 핵심 의미를 재정의하지 않고 계약을 소비해야 한다.
- Safety constraints (max loss, max trades, etc.) `SHOULD` be configurable in explicit config files.  
  안전 제약(최대 손실, 거래 횟수 등)은 명시적 설정 파일에서 조정 가능해야 한다.

---

## 3) Data Contract / 데이터 계약

### 3.1 OHLCV DataFrame Contract

- Candle-like data `MUST` use columns: `Open`, `High`, `Low`, `Close`, `Volume`.  
  캔들성 데이터는 반드시 `Open`, `High`, `Low`, `Close`, `Volume` 컬럼을 사용한다.
- Column names for OHLCV `MUST` match exact casing and spelling: `Open`, `High`, `Low`, `Close`, `Volume`.  
  OHLCV 컬럼명은 대소문자/철자를 정확히 `Open`, `High`, `Low`, `Close`, `Volume`으로 맞춰야 한다.
- Index `MUST` be datetime-like (`pd.to_datetime` compatible).  
  인덱스는 datetime 형태(`pd.to_datetime` 호환)여야 한다.
- Minute-level candle index name `MUST` be `Time` across brokers/DB outputs.  
  분봉 데이터의 인덱스 이름은 브로커/DB 출력 전 구간에서 반드시 `Time`으로 통일한다.
- Datetime format `SHOULD` follow `YYYY-MM-DD HH:MM:SS` for minute-level data.  
  분봉 데이터 시간 포맷은 `YYYY-MM-DD HH:MM:SS` 사용을 권장한다.
- Daily data `SHOULD` use `YYYY-MM-DD` where time precision is not required.  
  일봉 데이터는 시간 정밀도가 필요 없을 때 `YYYY-MM-DD` 사용을 권장한다.
- DB schema for candle tables `MUST` use `Time` as the timestamp column key used for range queries.  
  캔들 테이블 DB 스키마는 기간 조회 키로 `Time` 타임스탬프 컬럼을 반드시 사용한다.

### 3.2 Broker Response Shape (Minimum)

- `get_ticker_info` `MUST` return dict shape compatible with:
  `{'data': {'closing_price': ...}}`.  
  `get_ticker_info`는 최소한 `{'data': {'closing_price': ...}}` 형태를 만족해야 한다.
- `get_balance` `MUST` return `DataFrame` (empty allowed, but typed structure preserved).  
  `get_balance`는 `DataFrame`을 반환해야 한다(빈 값 허용, 구조 유지).
- Order methods (`market_buy/sell`, `limit_buy/sell`) `SHOULD` return unified status fields:
  `success`, `order_id`, `ticker`, `qty`, `type`, and optional `error`.  
  주문 메서드는 통일된 상태 필드 반환을 권장한다:
  `success`, `order_id`, `ticker`, `qty`, `type`, 필요 시 `error`.

---

## 4) Strategy and Signal Contract / 전략 및 시그널 계약

- Allowed `SignalType` values `MUST` remain:
  `BUY`, `SELL`, `HOLD`, `STRONG_BUY`, `STRONG_SELL`.  
  허용되는 `SignalType` 값은 반드시 다음을 유지한다:
  `BUY`, `SELL`, `HOLD`, `STRONG_BUY`, `STRONG_SELL`.
- `Signal.confidence` `SHOULD` stay in range `[0.0, 1.0]`.  
  `Signal.confidence`는 `[0.0, 1.0]` 범위를 유지하는 것을 권장한다.
- Strategies `SHOULD` include human-readable `reason` for debugging/analysis.  
  전략은 디버깅/분석을 위해 사람이 읽을 수 있는 `reason`을 포함하는 것이 좋다.
- New strategies `MUST` avoid side effects in `generate_signal`; it should be decision logic only.  
  신규 전략의 `generate_signal`은 부수효과 없이 판단 로직만 수행해야 한다.

---

## 5) Coding and Change Rules for AI / AI 코딩 및 변경 규칙

- AI `MUST` keep edits minimal and scoped to the requested task.  
  AI는 요청된 작업 범위 내에서 최소 변경만 수행해야 한다.
- AI `MUST` preserve existing public interfaces unless explicitly asked to change them.  
  명시적 요청이 없는 한 기존 공개 인터페이스를 유지해야 한다.
- AI `NEVER` writes secrets or tokens into source files, logs, docs, or tests.  
  AI는 비밀키/토큰을 소스, 로그, 문서, 테스트에 절대 기록하면 안 된다.
- AI agents `MUST NOT` open, read, or reproduce private credential/token files. Real credential files `MUST` remain outside the repository and be excluded from AI context (for example, with `.aiignore`); `.gitignore` alone does not prevent AI access.  
  AI 에이전트는 개인 자격 증명/토큰 파일을 열거나 읽거나 재현하면 안 된다. 실제 자격 증명 파일은 저장소 밖에 두고 `.aiignore` 등으로 AI 문맥에서 제외해야 하며, `.gitignore`만으로는 AI 접근이 차단되지 않는다.
- AI `SHOULD` prefer backward-compatible changes for strategy and broker interfaces.  
  AI는 전략/브로커 인터페이스에서 하위 호환 변경을 우선해야 한다.
- AI `MUST` avoid introducing inconsistent naming across modules for the same concept.  
  동일 개념에 대해 모듈 간 불일치한 네이밍을 도입하면 안 된다.
- AI `SHOULD` maximize code reusability by leveraging utilities and code from earlier pipeline phases when constructing new implementations.  
  AI는 새로운 구현을 작성할 때 이전 파이프라인 단계의 유틸리티와 코드를 최대한 활용하여 코드 재사용성을 높여야 한다.
- Script-style file names `MUST` use `stepNN_<action>.py` with zero-padded two-digit numbers (e.g., `step01_config.py`, `step02_run.py`).
  실행형 파일명은 반드시 2자리 0패딩 규칙 `stepNN_<action>.py`를 사용해야 한다(예: `step01_config.py`, `step02_run.py`).
- Directory names for module phases `MUST` use `phaseNN_<role>` with zero-padded two-digit numbers (e.g., `phase01_infrastructure`, `phase02_execution`).
  모듈 단계 디렉토리명은 반드시 2자리 0패딩 규칙 `phaseNN_<role>`를 사용해야 한다(예: `phase01_infrastructure`, `phase02_execution`).

---

## 6) Local Rule Files Policy / 로컬 규칙 파일 정책

- Current policy: single root spec only (`AI_SPEC.md`).  
  현재 정책: 루트 단일 명세(`AI_SPEC.md`)만 사용한다.
- Local `AI_RULE.md` files are optional extensions and `MUST NOT` contradict root spec.  
  로컬 `AI_RULE.md`는 선택적 확장 문서이며 루트 규칙과 충돌하면 안 된다.
- If local rules become necessary, they `MUST` include a top line:
  `This file extends AI_SPEC.md and cannot override it.`  
  로컬 규칙이 필요해지면 최상단에 다음 문장을 명시해야 한다:
  `This file extends AI_SPEC.md and cannot override it.`

---

## 7) Compliance Checklist / 준수 체크리스트

Before merge, maintainers and AI assistants `MUST` verify:
병합 전 관리자와 AI 어시스턴트는 반드시 다음을 확인한다:

- [ ] Contract compatibility preserved (`BrokerBase`, `StrategyBase`, `Signal`).
- [ ] DataFrame shape and datetime index contract preserved.
- [ ] No secret leakage in code/docs/tests.
- [ ] Rule conflicts resolved in favor of root `AI_SPEC.md`.
- [ ] KR/EN sections updated together.

---

## 8) Migration Notes / 마이그레이션 메모

Legacy rule documents are retained as references and will be gradually converged:
기존 rule 문서는 참고용으로 유지하며 점진적으로 통합한다:

- `j1_data_pipeline/phase00_trading_engine/0.rule.txt`
- `j2_strategy/0.rule.txt`
- `j3_back_test/phase01_infrastructure/database/db_logic/rule.txt`

---

## 9) Change Log / 변경 이력

- `1.0.3` (2026-04-17): Added code reusability principle for pipeline phase integration.
- `1.0.2` (2026-04-17): Integrated j4_tuning into j3_back_test phase04; unified tuning infrastructure in phase01.
- `1.0.1` (2026-04-16): Enforced candle timestamp key/name contract (`Time`) and exact OHLCV casing.
- `1.0.0` (2026-04-14): Initial strict bilingual root specification created.

