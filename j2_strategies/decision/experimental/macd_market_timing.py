from j2_strategy.decision.base import StrategyBase
from j2_strategy.decision.base.signal import Signal, create_hold_signal, create_sell_signal
import pandas as pd

class MacdMarketTiming(StrategyBase):
    """
    MACD를 이용한 마켓 타이밍 전략

    - 시장 지표의 MACD 선과 신호선(Signal Line)의 교차를 이용해 시장의 추세를 판단합니다.
    - MACD 선이 신호선을 상향 돌파하면 상승 추세(안전), 하향 돌파하면 하락 추세(위험)로 간주합니다.

    AI_SPEC §2.2: `generate_signal(...)`은 단일 `Signal` 객체를 반환한다.
    """

    def __init__(self, market_index_ticker=None, short_period=12, long_period=26, signal_period=9, **kwargs):
        """
        Args:
            market_index_ticker (str, optional): 시장 지수 티커 (멀티-티커 입력 시 필터링용)
            short_period (int): 단기 EMA 기간
            long_period (int): 장기 EMA 기간
            signal_period (int): 신호선(Signal Line) EMA 기간
        """
        super().__init__(**kwargs)
        self.market_index_ticker = market_index_ticker
        self.short_period = short_period
        self.long_period = long_period
        self.signal_period = signal_period
        self.strategy_name = f"MacdMarketTiming_{short_period}_{long_period}_{signal_period}"

    def _calculate_macd(self, series):
        """MACD 및 신호선을 계산합니다."""
        short_ema = series.ewm(span=self.short_period, adjust=False).mean()
        long_ema = series.ewm(span=self.long_period, adjust=False).mean()
        macd_line = short_ema - long_ema
        signal_line = macd_line.ewm(span=self.signal_period, adjust=False).mean()
        return macd_line, signal_line

    def generate_signal(self, data_df: pd.DataFrame) -> Signal:
        """
        MACD 마켓 타이밍 신호를 생성합니다.

        Args:
            data_df (pd.DataFrame): AI_SPEC §3.1 OHLCV 규격 데이터프레임.
                `ticker` 컬럼이 있고 `market_index_ticker`가 지정되면 해당 시장 지수만 사용.

        Returns:
            Signal: HOLD(상승/중립) 또는 STRONG_SELL·SELL(하락) 시그널.
        """
        # 시장 지수 필터 (옵션)
        if self.market_index_ticker is not None and 'ticker' in data_df.columns:
            market_data = data_df[data_df['ticker'] == self.market_index_ticker]['Close']
        else:
            market_data = data_df['Close']

        if len(market_data) < self.long_period + self.signal_period:
            return create_hold_signal(reason="데이터 부족: MACD 계산 불가")

        macd_line, signal_line = self._calculate_macd(market_data)

        latest_macd = macd_line.iloc[-1]
        latest_signal = signal_line.iloc[-1]
        previous_macd = macd_line.iloc[-2]
        previous_signal = signal_line.iloc[-2]

        is_golden_cross = latest_macd > latest_signal and previous_macd <= previous_signal
        is_dead_cross = latest_macd < latest_signal and previous_macd >= previous_signal
        is_market_safe = latest_macd > latest_signal

        if is_market_safe:
            return create_hold_signal(
                reason=f'MACD above Signal line ({"Golden Cross" if is_golden_cross else "Uptrend"}) '
                       f'(macd={float(latest_macd):.4f}, signal={float(latest_signal):.4f})'
            )
        # 하락 추세
        return create_sell_signal(
            confidence=0.8,
            reason=f'MACD below Signal line ({"Dead Cross" if is_dead_cross else "Downtrend"})',
            market_status='danger',
            action_type='sell_all',
            macd=float(latest_macd),
            signal_line=float(latest_signal),
        )

    def get_params(self):
        """전략의 파라미터를 반환합니다."""
        return {
            "strategy_name": self.strategy_name,
            "market_index_ticker": self.market_index_ticker,
            "short_period": self.short_period,
            "long_period": self.long_period,
            "signal_period": self.signal_period,
        }
