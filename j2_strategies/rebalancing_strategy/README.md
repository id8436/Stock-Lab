# 리밸런싱 전략 (Rebalancing Strategy)

이 디렉토리는 포트폴리오 리밸런싱 전략을 구현한 모듈들로 구성되어 있습니다.

## 전략 목록

### 1. ThresholdRebalancingStrategy
- 기존의 임계값 기반 리밸런싱 전략
- 특정 비중 이상으로 괴리가 발생하면 리밸런싱 수행

### 2. FixedRatioRebalancingStrategy (새로운 전략)
- 고정 비율 기반 포트폴리오 리밸런싱 전략
- 사용자가 지정한 고정 비율에 따라 포트폴리오를 자동으로 정리
- BTC 50%, ETH 30%, XRP 20%와 같은 고정 비중 설정 가능

## 구현 특징

### FixedRatioRebalancingStrategy
- **목표 비중**: 사용자가 지정한 고정 비중을 기반으로 리밸런싱
- **리밸런싱 조건**: 괴리가 설정된 임계값(기본 5%) 이상일 때 실행
- **주문 생성**: 현재 포트폴리오 상태와 목표 비중의 차이에 따라 매수/매도 주문 생성
- **금액 제한**: 최소/최대 주문 금액 설정 가능

## 사용 방법

```python
from j2_strategy.rebalancing_strategy.fixed_ratio_rebalancing import FixedRatioRebalancingStrategy

# 고정 비율 설정 (BTC 50%, ETH 30%, XRP 20%)
target_weights = {
    'BTC': 0.5,
    'ETH': 0.3,
    'XRP': 0.2
}

strategy = FixedRatioRebalancingStrategy(
    target_weights=target_weights,
    invested_ratio=1.0,
    trigger_mode="threshold",
    drift_threshold_pct=5.0,
    min_order_amount=10000,
    max_order_amount=1000000
)
```

## 백테스트 설정

백테스트 시에는 `j3_back_test/phase02_backtest/example/rebalancing/step01_config.py` 파일에서 전략을 설정할 수 있습니다.
