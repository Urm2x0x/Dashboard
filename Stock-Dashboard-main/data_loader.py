"""
data_loader.py
---------------
Handles fetching price data from Yahoo Finance (yfinance).

Pulling this into its own module keeps network/data-fetching logic
separate from the UI (charts/tabs) code, so each file has a single
responsibility and is easier to test or swap out later.
"""

import streamlit as st
import yfinance as yf

from config import PRICE_CACHE_TTL


@st.cache_data(ttl=PRICE_CACHE_TTL, show_spinner=False)
def _download_prices(ticker, start_date, end_date):
    """
    Cached yfinance download.

    Streamlit re-runs the whole script on every widget interaction, so
    without a cache each click re-downloaded the same range and Yahoo
    eventually started refusing the requests ("possibly delisted; no
    price data found"). A short TTL keeps the chart near-live while
    avoiding that.
    """
    return yf.download(ticker, start=start_date, end=end_date, auto_adjust=False)


def load_price_data(ticker, start_date, end_date):
    """
    Download historical price data for `ticker` between `start_date`
    and `end_date` using yfinance.

    Returns:
        A pandas.DataFrame with flattened columns (Open, High, Low,
        Close, Adj Close, Volume) if data was found, otherwise None.
    """
    try:
        # str() keeps the cache key stable across date/datetime inputs.
        data = _download_prices(ticker, str(start_date), str(end_date))
    except Exception as e:
        # Covers network issues, invalid ticker formats, rate limiting, etc.
        st.error(f"Failed to download data for '{ticker}': {e}")
        return None

    if data is None or data.empty:
        return None

    # yfinance can return MultiIndex columns (Price, Ticker) even for a
    # single ticker request — flatten down to just the price-field level
    # (Open, High, Low, Close, Adj Close, Volume).
    data.columns = data.columns.get_level_values(0)

    return data
