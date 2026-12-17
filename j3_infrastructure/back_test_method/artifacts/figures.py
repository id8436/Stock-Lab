"""Plotly Figure 빌더 (구 backtest_artifacts.py Section 3)."""
from __future__ import annotations

from typing import Optional

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


BUY_MARKER = dict(color="lime", size=11, symbol="triangle-up")
SELL_MARKER = dict(color="red", size=11, symbol="triangle-down")


def build_ticker_figure(price_df: pd.DataFrame, trade_df: Optional[pd.DataFrame], title: str) -> go.Figure:
    has_volume = "Volume" in price_df.columns
    fig = make_subplots(
        rows=2 if has_volume else 1,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.72, 0.28] if has_volume else [1.0],
        subplot_titles=(title, "Volume") if has_volume else (title,),
    )

    fig.add_trace(
        go.Candlestick(
            x=price_df["Time"],
            open=price_df["Open"],
            high=price_df["High"],
            low=price_df["Low"],
            close=price_df["Close"],
            name="Price",
        ),
        row=1,
        col=1,
    )

    if trade_df is not None and not trade_df.empty:
        buy_df = trade_df[trade_df["action"] == "BUY"]
        sell_df = trade_df[trade_df["action"] == "SELL"]

        if not buy_df.empty:
            fig.add_trace(
                go.Scatter(
                    x=buy_df["time"],
                    y=buy_df["price"],
                    mode="markers",
                    name="Buy",
                    marker=BUY_MARKER,
                    text=buy_df.get("account"),
                    hovertemplate="BUY<br>%{x}<br>Price %{y:,.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )

        if not sell_df.empty:
            custom_cols = ["account", "profit_rate"] if "profit_rate" in sell_df.columns else ["account"]
            custom_data = sell_df[custom_cols]
            hover = "SELL<br>%{x}<br>Price %{y:,.2f}<br>Account %{customdata[0]}"
            if "profit_rate" in sell_df.columns:
                hover += "<br>Profit %{customdata[1]:+.2f}%"
            hover += "<extra></extra>"
            fig.add_trace(
                go.Scatter(
                    x=sell_df["time"],
                    y=sell_df["price"],
                    mode="markers",
                    name="Sell",
                    marker=SELL_MARKER,
                    customdata=custom_data,
                    hovertemplate=hover,
                ),
                row=1,
                col=1,
            )

    if has_volume:
        colors = ["#2ca02c" if c >= o else "#d62728" for o, c in zip(price_df["Open"], price_df["Close"])]
        fig.add_trace(
            go.Bar(
                x=price_df["Time"],
                y=price_df["Volume"],
                marker=dict(color=colors),
                name="Volume",
                showlegend=False,
            ),
            row=2,
            col=1,
        )

    fig.update_layout(
        title=title,
        template="plotly_dark",
        height=900 if has_volume else 700,
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
    )
    return fig


def build_portfolio_figure(portfolio_df: pd.DataFrame, title: str = "Portfolio Equity Curve") -> str:
    """포트폴리오 자산곡선을 HTML 조각 (str) 으로 반환."""
    if portfolio_df.empty:
        return "<p>No portfolio history available.</p>"

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=portfolio_df["time"],
            y=portfolio_df["total"],
            mode="lines",
            name="Total Asset",
            line=dict(color="#4caf50", width=2),
        )
    )
    if "holdings" in portfolio_df.columns:
        fig.add_trace(
            go.Scatter(
                x=portfolio_df["time"],
                y=portfolio_df["holdings"],
                mode="lines",
                name="Holdings Value",
                line=dict(color="#ffa726", width=1),
            )
        )

    fig.update_layout(
        title=title,
        template="plotly_dark",
        height=460,
        hovermode="x unified",
        xaxis_title="Time",
        yaxis_title="Asset",
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn")

