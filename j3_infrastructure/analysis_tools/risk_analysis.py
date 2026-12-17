"""
리스크 분석

VaR, MDD, 샤프 비율 등 리스크 지표를 계산합니다.

데이터 포맷:
- portfolio_df: 포트폴리오 이력 (columns: time, total, holdings, cash)
- trades_df   : 거래 내역 (columns: time, action, profit_rate, fee, ...)
"""
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import pandas as pd
import numpy as np


class RiskAnalyzer:
    """리스크 분석기"""

    def __init__(
        self,
        portfolio_df: pd.DataFrame,
        trades_df: pd.DataFrame = None,
        initial_capital: float = None,
        payment_currency: str = "KRW",
    ):
        """
        Args:
            portfolio_df : 포트폴리오 이력 DataFrame (time, total 컬럼 필수)
            trades_df    : 거래 내역 DataFrame (action, profit_rate 컬럼 사용)
            initial_capital: 초기 자본 (지정 안 하면 portfolio_df 첫 행 total 사용)
            payment_currency: VaR 금액을 표시할 계좌 통화 코드
        """
        self.portfolio_df = portfolio_df.copy() if portfolio_df is not None else pd.DataFrame()
        self.trades_df = trades_df.copy() if trades_df is not None else pd.DataFrame()
        self.payment_currency = str(payment_currency or "KRW")

        if initial_capital is not None:
            self.initial_capital = float(initial_capital)
        elif not self.portfolio_df.empty and 'total' in self.portfolio_df.columns:
            self.initial_capital = float(self.portfolio_df['total'].iloc[0])
        else:
            self.initial_capital = 1_000_000

        # 포트폴리오 일별 수익률 (분봉이면 그대로 사용)
        self._returns: pd.Series = pd.Series(dtype=float)
        if not self.portfolio_df.empty and 'total' in self.portfolio_df.columns:
            total = pd.to_numeric(self.portfolio_df['total'], errors='coerce').dropna()
            if len(total) > 1:
                self._returns = total.pct_change().dropna()

    # ------------------------------------------------------------------
    # 공개 API
    # ------------------------------------------------------------------

    def analyze(self) -> dict:
        """전체 리스크 분석 수행 후 결과 dict 반환"""
        print(f"\n{'='*80}")
        print(f"⚠️ 리스크 분석")
        print(f"{'='*80}\n")

        mdd = self._calculate_mdd()
        print(f"📉 최대 낙폭 (MDD):  {mdd*100:.2f}%  {self._evaluate_mdd(mdd)}\n")

        var_95 = self._calculate_var(confidence=0.95)
        var_99 = self._calculate_var(confidence=0.99)
        print(f"💰 VaR (Value at Risk):")
        print(f"   95% 신뢰수준: {var_95*self.initial_capital:,.2f} {self.payment_currency}")
        print(f"   99% 신뢰수준: {var_99*self.initial_capital:,.2f} {self.payment_currency}\n")

        sharpe = self._calculate_sharpe_ratio()
        print(f"📊 샤프 비율: {sharpe:.3f}  {self._evaluate_sharpe(sharpe)}\n")

        sortino = self._calculate_sortino_ratio()
        print(f"📊 소티노 비율: {sortino:.3f}  {self._evaluate_sortino(sortino)}\n")

        max_consec = self._calculate_max_consecutive_losses()
        print(f"❌ 최대 연속 손실: {max_consec}회\n")

        volatility = self._calculate_volatility()
        print(f"📈 변동성: {volatility*100:.2f}%  {self._evaluate_volatility(volatility)}\n")

        risk_grade = self._calculate_risk_grade(mdd, sharpe, volatility)
        print(f"{'='*80}")
        print(f"🎯 종합 리스크 등급: {risk_grade}")
        print(f"{'='*80}\n")

        return {
            'mdd': mdd,
            'mdd_pct': mdd * 100,
            'var_95': var_95,
            'var_99': var_99,
            'sharpe': sharpe,
            'sortino': sortino,
            'max_consecutive_losses': max_consec,
            'volatility': volatility,
            'risk_grade': risk_grade,
        }

    # ------------------------------------------------------------------
    # 내부 계산 메서드
    # ------------------------------------------------------------------

    def _calculate_mdd(self) -> float:
        """최대 낙폭 (Maximum Drawdown) — portfolio_df의 total 컬럼 사용"""
        if self.portfolio_df.empty or 'total' not in self.portfolio_df.columns:
            return 0.0
        curve = pd.to_numeric(self.portfolio_df['total'], errors='coerce').dropna()
        if curve.empty:
            return 0.0
        running_max = curve.cummax()
        drawdown = (curve - running_max) / running_max
        return float(abs(drawdown.min()))

    def _calculate_var(self, confidence: float = 0.95) -> float:
        """VaR — 포트폴리오 수익률 분포 기반 (비율 반환)"""
        if self._returns.empty:
            return 0.0
        return float(abs(np.percentile(self._returns, (1 - confidence) * 100)))

    def _calculate_sharpe_ratio(self, risk_free_rate: float = 0.02) -> float:
        """샤프 비율 — 분봉 수익률 기준 (연환산 252일)"""
        if self._returns.empty or self._returns.std() == 0:
            return 0.0
        minutes_per_year = 252 * 390  # 하루 390분 가정
        n = len(self._returns)
        scale = np.sqrt(minutes_per_year) if n > 1000 else np.sqrt(252)
        rf_per_period = risk_free_rate / (minutes_per_year if n > 1000 else 252)
        excess = self._returns - rf_per_period
        return float(scale * excess.mean() / excess.std())

    def _calculate_sortino_ratio(self, risk_free_rate: float = 0.02) -> float:
        """소티노 비율 — 하방 위험만 고려"""
        if self._returns.empty:
            return 0.0
        minutes_per_year = 252 * 390
        n = len(self._returns)
        scale = np.sqrt(minutes_per_year) if n > 1000 else np.sqrt(252)
        rf_per_period = risk_free_rate / (minutes_per_year if n > 1000 else 252)
        excess = self._returns - rf_per_period
        downside = excess[excess < 0]
        if downside.empty or downside.std() == 0:
            return 0.0
        return float(scale * excess.mean() / downside.std())

    def _calculate_max_consecutive_losses(self) -> int:
        """최대 연속 손실 횟수 — trades_df의 SELL profit_rate 사용"""
        if self.trades_df.empty or 'profit_rate' not in self.trades_df.columns:
            return 0
        sells = self.trades_df[self.trades_df.get('action', pd.Series()) == 'SELL'] \
            if 'action' in self.trades_df.columns else self.trades_df
        if sells.empty:
            return 0
        max_streak = current_streak = 0
        for p in pd.to_numeric(sells['profit_rate'], errors='coerce').dropna():
            if p < 0:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0
        return max_streak

    def _calculate_volatility(self) -> float:
        """변동성 (연환산 표준편차)"""
        if self._returns.empty:
            return 0.0
        n = len(self._returns)
        scale = np.sqrt(252 * 390) if n > 1000 else np.sqrt(252)
        return float(self._returns.std() * scale)

    # ------------------------------------------------------------------
    # 평가 / 등급
    # ------------------------------------------------------------------

    def _evaluate_mdd(self, mdd: float) -> str:
        if mdd < 0.10:
            return "🟢 우수 (10% 미만)"
        elif mdd < 0.20:
            return "🟡 양호 (10~20%)"
        elif mdd < 0.30:
            return "🟠 주의 (20~30%)"
        return "🔴 위험 (30% 이상)"

    def _evaluate_sharpe(self, sharpe: float) -> str:
        if sharpe > 2:
            return "🟢 우수 (2 이상)"
        elif sharpe > 1:
            return "🟡 양호 (1~2)"
        elif sharpe > 0:
            return "🟠 보통 (0~1)"
        return "🔴 불량 (0 미만)"

    def _evaluate_sortino(self, sortino: float) -> str:
        if sortino > 2:
            return "🟢 우수"
        elif sortino > 1:
            return "🟡 양호"
        return "🟠 보통"

    def _evaluate_volatility(self, volatility: float) -> str:
        if volatility < 0.15:
            return "🟢 낮음 (안정적)"
        elif volatility < 0.30:
            return "🟡 보통"
        return "🔴 높음 (불안정)"

    def _calculate_risk_grade(self, mdd: float, sharpe: float, volatility: float) -> str:
        score = 0
        if mdd < 0.10:
            score += 3
        elif mdd < 0.20:
            score += 2
        elif mdd < 0.30:
            score += 1

        if sharpe > 2:
            score += 3
        elif sharpe > 1:
            score += 2
        elif sharpe > 0:
            score += 1

        if volatility < 0.15:
            score += 3
        elif volatility < 0.30:
            score += 2
        else:
            score += 1

        if score >= 8:
            return "A (매우 안정적)"
        elif score >= 6:
            return "B (안정적)"
        elif score >= 4:
            return "C (보통)"
        return "D (불안정)"


# ------------------------------------------------------------------
# CLI 진입점 (하위 호환용)
# ------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='리스크 분석')
    parser.add_argument('--portfolio', required=True, help='포트폴리오 이력 CSV (portfolio_history.csv)')
    parser.add_argument('--trades', default=None, help='거래 내역 CSV (trades.csv, 선택)')
    args = parser.parse_args()

    port_df = pd.read_csv(args.portfolio)
    tr_df = pd.read_csv(args.trades) if args.trades else None
    RiskAnalyzer(port_df, tr_df).analyze()
