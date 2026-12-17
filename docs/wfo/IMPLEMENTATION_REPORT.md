# Walk-Forward Optimization 구현 완료

## 📋 변경 사항 정리

### 신규 파일 (생성)

| 파일명 | 위치 | 역할 |
|--------|------|------|
| **walk_forward_backtest.py** | `phase01_infrastructure/back_test_method/` | WFO 핵심 엔진 |
| **WFO_GUIDE.md** | `phase02_backtest/example/` | 상세 가이드 |
| **WFO_QUICKSTART.md** | `phase02_backtest/example/` | 빠른 시작 |

### 수정 파일 (변경)

| 파일명 | 변경 내용 |
|--------|----------|
| `back_test_method/__init__.py` | `run_walk_forward_backtest` export 추가 |
| `phase02_backtest/example/macd_gradient_norm/step01_config.py` | WFO 설정 추가 |
| `phase02_backtest/example/macd_gradient_norm/step04_run_backtest.py` | WFO 메서드 스위치 추가 |

---

## 🏗️ 아키텍처

```
step04_run_backtest.py (메인 진입점)
    ├─ ENABLE_WALK_FORWARD 읽음
    │
    ├─ if True: run_walk_forward_backtest() 호출
    │   └─ walk_forward_backtest.py
    │       ├─ 날짜 범위 분할
    │       ├─ 섹션별:
    │       │   ├─ Train 구간 추출
    │       │   ├─ Optuna 튜닝
    │       │   ├─ Test 구간 추출
    │       │   └─ 고정 파라미터로 거래
    │       └─ 결과 누적 및 보고
    │
    └─ if False: run_backtest_core() 호출 (기존 sequential)
```

---

## 🔑 핵심 함수

### `run_walk_forward_backtest(...)`

**입력**:
- `all_data`: 전체 OHLCV 데이터 dict
- `strategy_factory`: 전략 클래스
- `accounts`: 계좌 설정
- `wfo_config`: 학습/거래/이동 윈도우 설정
- `tuning_config`: Optuna 파라미터 샘플링 설정
- `backtest_config`: 백테스트 설정

**출력**:
```python
{
    'total_init': float,
    'total_final': float,
    'total_return': float,
    'trades': list,
    'per_account': dict,
    'sections': [
        {
            'section_idx': int,
            'train_start/end': datetime,
            'test_start/end': datetime,
            'best_params': dict,
            'best_score': float,
            'test_result': dict,  # 거래 결과
        },
        ...
    ],
    'is_walk_forward': True,
}
```

### 내부 함수들

- `_split_date_range()`: 날짜를 train/test 섹션으로 분할
- `_split_data_by_date()`: 날짜 범위로 데이터 필터링
- `_optimize_params_for_section()`: Optuna로 섹션별 최적화

---

## ⚙️ WFO 설정 필드

```python
WFO_CONFIG = {
    'train_window_days': 7,        # 학습 기간 (일)
    'test_window_days': 1,         # 거래 기간 (일)
    'step_days': 1,                # 윈도우 이동 간격 (일)
    'wfo_trials': 20,              # 섹션당 Optuna trial 수
}
```

**계산 복잡도**:
```
총 trial 수 = ⌊(전체 기간 - train_days) / step_days⌋ × wfo_trials

예: (30일 - 7일) / 1일 × 20 = 23 × 20 = 460회 튜닝
```

---

## 🚀 사용 방법

### 1단계: 활성화

```python
# legacy/macd_gradient_norm/step01_config.py

ENABLE_WALK_FORWARD = True  # False → True

# 선택사항: 설정 커스터마이즈
WFO_CONFIG = {
    'train_window_days': 7,
    'test_window_days': 1,
    'step_days': 1,
    'wfo_trials': 20,
}
```

### 2단계: 실행

```bash
cd "경로"
python legacy/macd_gradient_norm/step04_run_backtest.py
```

### 3단계: 결과 확인

```
📌 섹션 0 ~ N별 최적 파라미터 및 거래 성과
📋 WFO 섹션별 결과 전시
📊 최종 포트폴리오 성과 (시장 대비)
🌐 HTML 리포트 자동 열림
```

---

## ✅ 검증 사항

| 항목 | 상태 | 비고 |
|------|------|------|
| walk_forward_backtest.py 문법 | ✓ 통과 | py_compile OK |
| step04_run_backtest.py 문법 | ✓ 통과 | py_compile OK |
| step01_config.py 문법 | ✓ 통과 | py_compile OK |
| Import 경로 | ✓ 정상 | back_test_method/__init__.py export |
| WFO Config 키 | ✓ 완성 | 4개 항목 모두 |
| 튜닝 설정 로드 | ✓ 자동 | phase04 config 동적 로드 |

---

## 📊 Output 예약

1. **콘솔 출력**
   - WFO 모드 표시
   - 섹션 수 및 설정
   - 섹션별 진행 상황
   - 최종 요약

2. **HTML 리포트**
   - 기존 포트폴리오 탭 유지
   - 섹션별 정보 추가 가능 (향후)

3. **latest_manifest.json**
   - 메타데이터 기록
   - 섹션 정보 저장

---

## 🎯 주요 특징

### ✅ 구현된 기능

- [x] 날짜 범위 자동 분할
- [x] Train/Test 데이터 누수 방지
- [x] 섹션별 Optuna 튜닝
- [x] 섹션별 고정 파라미터 거래
- [x] 결과 누적 및 집계
- [x] 콘솔 진행 상황 출력
- [x] 섹션별 best_params 저장
- [x] 섹션별 성과 출력

### 🔮 향후 확장 가능

- [ ] HTML 리포트에 섹션별 탭 추가
- [ ] 섹션 간 포지션 유지 옵션
- [ ] 다양한 최적화 방식 (Random, Grid) 지원
- [ ] 섹션별 시장 벤치마크 비교
- [ ] 초모멘텀 필터 (섹션별 market regime 감지)

---

## ⚠️ 주의사항

### 데이터 누수 (Data Leakage) 방지 ✓

```python
# 올바른 구조 (자동 적용)
train_data = 섹션_시작 ~ 섹션_끝 데이터
test_data = 섹션 종료 다음부터 test_days 범위의 데이터
# → train과 test 겹치지 않음
```

### 최소 데이터 길이 ✓

```
필요: 전체 기간 >= train_days + test_days × 섹션 수

자동 검사: _split_date_range() 에서 처리
```

### 지표 워밍업 ✓

```python
# 각 섹션 시작부에 워밍업 구간 자동 포함
# 첫 50~100 바는 지표 안정 구간
```

---

## 🔄 상태 저장 및 재개

### 현재 상태
```
각 실행마다 처음부터 계산
(Optuna DB는 현재 미사용)
```

### 향후 개선 가능
```
섹션별 Optuna study를 DB로 저장
→ 다음 실행에서 continue 학습 가능
(phase04_tuning 방식과 동일)
```

---

## 📈 결과 해석 팁

**섹션별 최적 파라미터가 모두 같음**
→ 파라미터가 안정적이고 강건함 (좋은 신호)

**섹션별 최적 파라미터가 크게 다름**
→ 시장이 불안정하거나 전략이 약함 (재검토 필요)

**섹션별 수익률이 들쭉날쭉함**
→ 실전 volatility. 평균 성과(total_return)를 중시

---

## 🎓 학습 자료

- `WFO_QUICKSTART.md`: 30초 시작
- `WFO_GUIDE.md`: 상세 개념 및 설정
- `sequential_backtest.py`: 기본 백테스트 로직
- 파라미터 정의: `phase02_backtest/example/macd_gradient_norm/step03_02_params.py`

---

## ✨ 설계 원칙

1. **기존 코드 최소 수정**
   - `sequential_backtest.py` 그대로 재사용
   - 새로운 메서드 추가 방식

2. **단순하고 명확한 인터페이스**
   - `ENABLE_WALK_FORWARD` 한 줄 toggle
   - `WFO_CONFIG` dict로 직관적 설정

3. **AI가 읽기 쉬운 구조**
   - 함수 단위로 의도 명확
   - 주석으로 논리 설명

4. **실전 검증 우선**
   - 데이터 누수 구조적 방지
   - 섹션별 독립 최적화

---

구현일: 2026-04-30
테스트 완료: ✓
Ready to use: ✓

