"""
app.py
-------
Main entry point for the Real-Time Stock Market Dashboard.

This file only wires things together — it collects sidebar inputs,
loads data, and calls out to the other modules to draw the UI:
    1. data_loader.py -> fetches price data from yfinance
    2. charts.py       -> draws the top-level charts (the original
                           "first part" of the single-file script)
    3. tabs.py          -> draws the Pricing / Fundamental / News
                           tabs (the original "second part")

Run with:  streamlit run app.py
"""

import datetime
import streamlit as st

from config import DEFAULT_TICKER, DEFAULT_LOOKBACK_DAYS
from data_loader import load_price_data
from charts import plot_price_line_chart, plot_candlestick_chart
from tabs import render_tabs


st.title('Real-Time Stock Market Dashboard')

# --- Sidebar inputs ----------------------------------------------------
# Default ticker so the dashboard doesn't open blank
ticker = st.sidebar.text_input('Ticker', value=DEFAULT_TICKER)

start_date = st.sidebar.date_input(
    'Start Date',
    datetime.date.today() - datetime.timedelta(days=DEFAULT_LOOKBACK_DAYS)
)
end_date = st.sidebar.date_input('End Date', datetime.date.today())

# Tracks the fetched data so we know below whether it's safe to render
# the tabs (fixes a bug in the original script, see README).
data = None

# --- Main chart section --------------------------------------------------
# Check if the user has typed anything in the ticker box
if ticker.strip():
    data = load_price_data(ticker, start_date, end_date)

    # Check if data actually exists
    if data is not None:
        plot_price_line_chart(data, ticker)
        plot_candlestick_chart(data, ticker)  # NEW chart
    else:
        st.warning("No data found. Please check the ticker symbol or expand the date range.")
else:
    # Message shown when the user clears out the text input field
    st.info("Please enter a valid stock ticker symbol (e.g., AAPL, TSLA, MSFT) in the sidebar.")


# --- Tabs section ----------------------------------------------------------
# Only render tabs once we actually have data for them to display
if data is not None:
    render_tabs(data, ticker)
