from j2_strategy.decision.base.strategy_base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType
import pandas as pd

class RsiMarketTiming(StrategyBase):
    """
    RSI를 이용한 마켓 타이밍 전략

    - 시장 지표의 RSI 값을 이용해 과매수/과매도 상태를 판단하여 시장 위험을 관리합니다.
    - RSI가 특정 임계값(예: 70)을 넘어 과매수 상태로 진입하면 시장이 과열되었다고 판단하여 위험 신호로 간주하고,
      다른 임계값(예: 30) 아래로 내려가 과매도 상태가 되면 반등을 기대할 수 있는 기회로 볼 수도 있지만,
      여기서는 주로 하락 추세에서의 위험 회피에 초점을 맞춥니다.
    - 간단한 버전: RSI가 50 이상이면 상승 추세, 50 미만이면 하락 추세로 판단합니다.
    """

    def __init__(self, market_index_ticker, rsi_period=14, threshold=50):
        """
        Args:
            market_index_ticker (str): 시장 지수로 사용할 티커
            rsi_period (int): RSI 계산 기간
            threshold (int): 상승/하락 추세를 나누는 RSI 임계값 (기본값: 50)
        """
        super().__init__()
        self.market_index_ticker = market_index_ticker
        self.rsi_period = rsi_period
        self.threshold = threshold
        self.strategy_name = f"RsiMarketTiming_{rsi_period}_{threshold}"

    def _calculate_rsi(self, series):
        """RSI를 계산합니다."""
        delta = series.diff(1)
        gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_period).mean()

        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def generate_signals(self, data):
        """
        RSI 마켓 타이밍 신호를 생성합니다.

        Args:
            data (pd.DataFrame): 'ticker'와 'Close' 컬럼을 포함하는 시계열 데이터.

        Returns:
            dict: {ticker: Signal} 형태의 신호 딕셔너리.
        """
        signals = {}
        today = data.index[-1]

        # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Close'로 사용해야 함
        market_data = data[data['ticker'] == self.market_index_ticker]['Close']

        if len(market_data) < self.rsi_period + 1:
            # 데이터가 부족하여 RSI를 계산할 수 없음
            return signals

        # RSI 계산
        rsi = self._calculate_rsi(market_data)
        latest_rsi = rsi.iloc[-1]

        # 시장 추세 판단
        is_market_safe = latest_rsi > self.threshold

        if is_market_safe:
            signals['market_status'] = Signal(
                ticker=self.market_index_ticker,
                order_type='hold',
                price=market_data.iloc[-1],
                quantity=0,
                timestamp=today,
                meta={'status': 'safe', 'rsi': latest_rsi, 'threshold': self.threshold}
            )
        else: # is_market_danger
            signals['ALL'] = Signal(
                ticker='ALL',
                order_type='sell',
                price=0,
                quantity=1.0, # 100% 매도
                timestamp=today,
                meta={'status': 'danger', 'rsi': latest_rsi, 'threshold': self.threshold}
            )

        return signals

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        """
        StrategyBase 계약(단일 OHLCV 시계열) 충족용 어댑터.

        data_df 자체를 시장 지수의 OHLCV로 간주해 RSI 기반으로 판단합니다.
        여러 티커를 한 번에 필터링하려면 generate_signals()를 사용하세요.
        """
        if data_df is None or len(data_df) < self.rsi_period + 1:
            return Signal(signal_type=SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        close = data_df['Close']
        rsi = self._calculate_rsi(close)
        latest_rsi = rsi.iloc[-1]

        if pd.isna(latest_rsi):
            return Signal(signal_type=SignalType.HOLD, confidence=0.0, reason='RSI 계산 불가')

        if latest_rsi > self.threshold:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f'시장 안전 (RSI {latest_rsi:.1f} > {self.threshold})',
                metadata={'rsi': float(latest_rsi), 'status': 'safe'}
            )

        return Signal(
            signal_type=SignalType.SELL,
            confidence=1.0,
            reason=f'시장 위험 (RSI {latest_rsi:.1f} <= {self.threshold})',
            metadata={'rsi': float(latest_rsi), 'status': 'danger'}
        )

    def get_params(self):
        """
        전략의 파라미터를 반환합니다.
        """
        return {
            "strategy_name": self.strategy_name,
            "market_index_ticker": self.market_index_ticker,
            "rsi_period": self.rsi_period,
            "threshold": self.threshold,
        }

