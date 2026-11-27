"""
charts.py
----------
All chart-building logic for the dashboard's main (non-tab) section.

Contains:
- plot_price_line_chart: the original "Adj Close over time" line chart
- plot_candlestick_chart: NEW — an OHLC candlestick chart. The line chart
  only shows the closing trend; a candlestick chart also shows each day's
  Open/High/Low, which makes daily volatility and price swings visible.
"""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


def plot_price_line_chart(data, ticker):
    """Plot Adjusted Close price over time as a line chart (original chart)."""
    fig = px.line(
        data,
        x=data.index,
        y='Adj Close',
        title=ticker,
        labels={'x': 'Date', 'y': 'Adj Close'}
    )
    st.plotly_chart(fig)


def plot_candlestick_chart(data, ticker):
    """
    NEW CHART: Plot an OHLC candlestick chart for `ticker`.

    Useful alongside the line chart because it shows each day's full
    trading range (Open/High/Low/Close), not just the closing price.
    """
    fig = go.Figure(
        data=[go.Candlestick(
            x=data.index,
            open=data['Open'],
            high=data['High'],
            low=data['Low'],
            close=data['Close'],
            name=ticker
        )]
    )
    fig.update_layout(
        title=f'{ticker} - Candlestick Chart',
        xaxis_title='Date',
        yaxis_title='Price',
        xaxis_rangeslider_visible=False
    )
    st.plotly_chart(fig)
