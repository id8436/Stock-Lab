## Walk-Forward Optimization - 빠른 시작 가이드

### 30초 설정

```python
# legacy/macd_gradient_norm/step01_config.py

# 58번 줄 근처:
ENABLE_WALK_FORWARD = True  # ← False를 True로 변경
```

### 1분 테스트 실행

```bash
cd "D:\OneDrive - 원주중학교\for coding computer\coin"
python legacy/macd_gradient_norm/step04_run_backtest.py
```

###  What It Does

1. **학습(Train) 단계**: 과거 7일로 Optuna 최적화 (20회 trial)
2. **거래(Test) 단계**: 최적 파라미터로 다음 1일 거래
3. **반복**: 매일 새로운 최적화 진행
4. **결과**: 섹션별 이익/손실 + 최종 포트폴리오 성과

###  Output 예상

```
모드: Walk-Forward Optimization
  Train: 7일 | Test: 1일 | Step: 1일
  Trials/Section: 20회

분할된 섹션: 23개

 섹션별 튜닝 + 거래 시작

 섹션 0
  Train: 2026-04-01 ~ 2026-04-08
  Test:  2026-04-08 ~ 2026-04-09
  ✅ 최적 파라미터 찾음 (점수: 5.23%)
   거래 결과: +12,000원 (+0.24%)
  
[... 섹션 1~22 생략 ...]

 WFO 완료
  섹션 수: 23개
  총 거래: 156건

[최종 결과 요약 및 시장 대비 성과]
```

### ⚙️ 설정 변경

**시간이 부족하면** (테스트용)

```python
WFO_CONFIG = {
    'train_window_days': 3,
    'test_window_days': 1,
    'step_days': 1,
    'wfo_trials': 5,          # ← 5회로 줄임
}
# 예상 시간: 5분 이내
```

**정확도를 원하면** (심화)

```python
WFO_CONFIG = {
    'train_window_days': 14,
    'test_window_days': 2,
    'step_days': 2,
    'wfo_trials': 30,
}
# 예상 시간: 1~2시간
```

###  순차 백테스트로 되돌리기

```python
ENABLE_WALK_FORWARD = False  # ← True를 False로
```

###  결과 파일

```
results/
  ├─ backtest_result.csv        # 거래 기록
  ├─ backtest_report.html       #  메인 리포트 (자동 열림)
  ├─ latest_manifest.json       # 메타데이터
  └─ [기타]
```

### ❓ 자주 묻는 질문

**Q. 너무 오래 걸려요.**
A. `wfo_trials` 줄이기 (20 → 10), `step_days` 늘리기 (1 → 2)

**Q. 더 나은 결과를 얻으려면?**
A. `train_window_days` 늘리기 (7 → 14), `wfo_trials` 늘리기 (20 → 50)

**Q. 섹션별 파라미터 차이가 크면?**
A. 불안정한 환경 신호. 다른 전략이나 더 많은 학습 데이터 고려.

**Q. 일반 백테스트가 더 좋은 수익률을 주면?**
A. 정상. WFO는 과최적화를 줄이는 것이지, 수익 극대화가 목표 아님.
   안정성(MDD 감소, Sharpe 개선)에 집중하세요.

---

### 원리

```
[이전 7일 학습] → [다음 1일 거래]
        ↓ 1일 이동 ↓
[다음 7일 학습] → [그 다음 1일 거래]
        ↓ 반복 ↓
```

**핵심**: 미래 데이터로 최적화하지 않음 = 현실적 검증

---

더 자세한 내용: `WFO_GUIDE.md` 참조

