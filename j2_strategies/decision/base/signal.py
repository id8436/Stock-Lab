"""
전략 신호 정의

Signal 클래스: 불변 데이터 구조 (dataclass)
create_*_signal 함수: 편의용 팩토리 패턴

사용 예시:
    # 팩토리 함수 (간편, 권장)
    signal = create_buy_signal(target_price=50000, confidence=0.7, reason="골든크로스")

    # 직접 생성 (모든 파라미터 명시)
    signal = Signal(signal_type=SignalType.BUY, target_price=50000, confidence=0.7)
"""
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Dict, Any


class SignalType(Enum):
    """거래 신호 타입"""
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    STRONG_BUY = "strong_buy"  # 강한 매수 신호
    STRONG_SELL = "strong_sell"  # 강한 매도 신호


@dataclass
class Signal:
    """전략 신호 클래스"""
    signal_type: SignalType
    target_price: Optional[float] = None  # 목표가 (매수 시)
    stop_loss: Optional[float] = None  # 손절가
    confidence: float = 0.0  # 신호 신뢰도 (0~1)
    reason: str = ""  # 신호 발생 이유
    metadata: Optional[Dict[str, Any]] = None  # 추가 정보

    def is_buy(self) -> bool:
        """매수 신호인지 확인"""
        return self.signal_type in [SignalType.BUY, SignalType.STRONG_BUY]

    def is_sell(self) -> bool:
        """매도 신호인지 확인"""
        return self.signal_type in [SignalType.SELL, SignalType.STRONG_SELL]

    def is_hold(self) -> bool:
        """홀드 신호인지 확인"""
        return self.signal_type == SignalType.HOLD


# ── 팩토리 함수 ──────────────────────────────────────────

def create_buy_signal(target_price: float = None, confidence: float = 0.5,
                      reason: str = "", **kwargs) -> Signal:
    """매수 신호 생성. **kwargs는 metadata에 저장됩니다."""
    return Signal(
        signal_type=SignalType.BUY,
        target_price=target_price,
        confidence=confidence,
        reason=reason,
        metadata=kwargs
    )


def create_sell_signal(confidence: float = 0.5, reason: str = "", **kwargs) -> Signal:
    """매도 신호 생성. **kwargs는 metadata에 저장됩니다."""
    return Signal(
        signal_type=SignalType.SELL,
        confidence=confidence,
        reason=reason,
        metadata=kwargs
    )


def create_hold_signal(reason: str = "") -> Signal:
    """홀드 신호 생성."""
    return Signal(
        signal_type=SignalType.HOLD,
        reason=reason
    )

