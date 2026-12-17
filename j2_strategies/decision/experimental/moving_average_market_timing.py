from j2_strategy.decision.base.strategy_base import StrategyBase
from j2_strategy.decision.base.signal import Signal, SignalType
import pandas as pd

class MovingAverageMarketTimingStrategy(StrategyBase):
    """
    이동평균선을 이용한 마켓 타이밍 전략

    - 시장 지표(예: KOSPI, S&P 500)가 특정 이동평균선 위에 있을 때만 투자를 허용하고,
      아래로 내려가면 모든 포지션을 청산하여 시장 위험을 회피합니다.

      어떤 책 저자의 주장으로선 시장지수가 20일 선 아래로 가면 매도하는 전략.
      기가막히게 폭락장을 피할 수 있다고 한다. 혹은 3,5,10일 선 등 다양한 바리에이션 가능.
    """

    def __init__(self, market_index_ticker, moving_average_period=20):
        """
        Args:
            market_index_ticker (str): 시장 지수로 사용할 티커
            moving_average_period (int): 이동평균선 계산 기간 (기본값: 20)
        """
        super().__init__()
        self.market_index_ticker = market_index_ticker
        self.moving_average_period = moving_average_period
        self.strategy_name = f"MovingAverageMarketTiming_{moving_average_period}d"

    def generate_signals(self, data):
        """
        마켓 타이밍 신호를 생성합니다.

        Args:
            data (pd.DataFrame): 'ticker'와 'Close' 컬럼을 포함하는 시계열 데이터.
                                 시장 지수 데이터가 포함되어 있어야 합니다.

        Returns:
            dict: {ticker: Signal} 형태의 신호 딕셔너리.
                  매도 신호는 'ALL'이라는 특수 티커를 사용해 모든 포지션 청산을 의미할 수 있습니다.
        """
        signals = {}
        today = data.index[-1]

        # AI_SPEC §3.1: OHLCV 컬럼명은 대소문자/철자를 정확히 'Close'로 사용해야 함
        market_data = data[data['ticker'] == self.market_index_ticker]['Close']

        if len(market_data) < self.moving_average_period:
            # 데이터가 부족하여 이동평균을 계산할 수 없음
            return signals

        # 이동평균 계산
        moving_average = market_data.rolling(window=self.moving_average_period).mean().iloc[-1]
        current_price = market_data.iloc[-1]

        # 절대 모멘텀 조건: 시장이 상승 추세에 있을 때만 진입
        is_market_safe = current_price > moving_average

        if is_market_safe:
            # 시장이 안전하다고 판단될 경우, 개별 전략에 진입/유지 신호를 맡김
            # 여기서는 별도의 신호를 생성하지 않거나, 'hold' 또는 'market_ok' 같은 상태를 반환할 수 있음
            # 예시로, 'market_ok' 신호를 생성하여 다른 전략에서 활용하도록 할 수 있습니다.
            signals['market_status'] = Signal(
                ticker=self.market_index_ticker,
                order_type='hold', # 'hold'는 실제 주문이 아닌 상태를 나타냄
                price=current_price,
                quantity=0,
                timestamp=today,
                meta={'status': 'safe', 'ma': moving_average}
            )
        else:
            # 시장이 위험하다고 판단될 경우, 모든 포지션을 청산하는 매도 신호 생성
            # 실제 백테스터나 실행 엔진에서 'ALL' 티커를 해석하여 모든 보유 종목을 매도하도록 구현해야 함
            signals['ALL'] = Signal(
                ticker='ALL',
                order_type='sell',
                price=0, # 특정 가격이 의미 없음
                quantity=1.0, # 100% 매도를 의미
                timestamp=today,
                meta={'status': 'danger', 'reason': f'Market index below {self.moving_average_period}-day MA'}
            )

        return signals

    def generate_signal(self, data_df: pd.DataFrame, restore_info=None) -> Signal:
        """
        StrategyBase 계약(단일 OHLCV 시계열) 충족용 어댑터.

        data_df 자체를 시장 지수의 OHLCV로 간주해 이동평균 상/하 여부로 판단합니다.
        여러 티커를 한 번에 필터링하려면 generate_signals()를 사용하세요.
        """
        if data_df is None or len(data_df) < self.moving_average_period:
            return Signal(signal_type=SignalType.HOLD, confidence=0.0, reason='데이터 부족')

        close = data_df['Close']
        ma = close.rolling(window=self.moving_average_period).mean().iloc[-1]
        current_price = close.iloc[-1]

        if pd.isna(ma):
            return Signal(signal_type=SignalType.HOLD, confidence=0.0, reason='이동평균 계산 불가')

        if current_price > ma:
            return Signal(
                signal_type=SignalType.HOLD,
                confidence=0.0,
                reason=f'시장 안전 (현재가 {current_price:.2f} > MA{self.moving_average_period} {ma:.2f})',
                metadata={'ma': float(ma), 'status': 'safe'}
            )

        return Signal(
            signal_type=SignalType.SELL,
            confidence=1.0,
            reason=f'시장 위험: {self.moving_average_period}일선 이탈 (현재가 {current_price:.2f} <= MA {ma:.2f})',
            metadata={'ma': float(ma), 'status': 'danger'}
        )

    def get_params(self):
        """
        전략의 파라미터를 반환합니다.
        """
        return {
            "strategy_name": self.strategy_name,
            "market_index_ticker": self.market_index_ticker,
            "moving_average_period": self.moving_average_period
        }


# 하위 호환용 별칭 (과거 파일명 기준 클래스명). 신규 코드는 MovingAverageMarketTimingStrategy를 사용할 것.
MovingAverageMarketTiming = MovingAverageMarketTimingStrategy


