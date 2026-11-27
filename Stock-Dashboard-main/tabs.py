"""
tabs.py
--------
Builds the three dashboard tabs: Pricing Data, Fundamental Data, and
Recent News. This is the "second part" of the original single-file
script, split out so it's self-contained and easier to modify or test
without touching the main chart/entry-point code.
"""

import numpy as np
import streamlit as st
from stocknews import StockNews

from config import FUNDAMENTALS_CACHE_TTL, NEWS_ARTICLE_COUNT, NEWS_CACHE_TTL
from fundamentals import AV_ENDPOINTS, load_fundamentals


def render_pricing_tab(data):
    """Show daily % change, annualized return, and annualized std. dev."""
    st.header('Price Movements')

    data2 = data.copy()  # avoid mutating the original `data` DataFrame
    data2['% Change'] = data['Adj Close'] / data['Adj Close'].shift(1) - 1
    data2.dropna(inplace=True)
    st.write(data2)

    annual_return = data2['% Change'].mean() * 252 * 100
    st.write('Annual Return is ', annual_return, '%')

    stdev = np.std(data2['% Change']) * np.sqrt(252)
    st.write('Standard Deviation is ', stdev * 100, '%')


@st.cache_data(ttl=NEWS_CACHE_TTL, show_spinner="Loading recent news…")
def _load_news(ticker):
    """
    Read the RSS news feed for `ticker`.

    Cached because the feed is slow and Streamlit reruns this tab on every
    widget interaction; without the cache each click re-downloads it.
    """
    sn = StockNews(ticker, save_news=False)
    return sn.read_rss()


def render_fundamental_tab(ticker):
    """Show Balance Sheet, Income Statement, and Cash Flow statements."""
    # Fetched through fundamentals.py, which caches the result and spaces
    # out Alpha Vantage requests (see that module for why this matters).
    bundle = load_fundamentals(ticker)

    if bundle.error:
        st.error(bundle.error)
        _render_refresh_button()
        return

    if bundle.notice:
        st.info(bundle.notice)

    for key, (title, _method) in AV_ENDPOINTS.items():
        st.subheader(title)
        table = bundle.tables.get(key)
        if table is None:
            st.warning(f"{title} isn't available for '{ticker}'.")
        else:
            st.write(table)

    cached_hours = FUNDAMENTALS_CACHE_TTL // 3600
    st.caption(f"Source: {bundle.source} · cached for {cached_hours}h")
    _render_refresh_button()


def _render_refresh_button():
    """Let the user force a re-fetch instead of waiting for the cache to expire."""
    if st.button("Refresh fundamental data"):
        load_fundamentals.clear()
        st.rerun()


def render_news_tab(ticker):
    """Show the most recent news headlines and sentiment for `ticker`."""
    st.write('News')
    st.header(f'News of {ticker}')

    try:
        df_news = _load_news(ticker)
    except Exception as e:
        st.error(f"Couldn't load news for '{ticker}': {e}")
        return

    # Guard against fewer articles being returned than expected so we
    # don't hit an IndexError looping past the end of df_news.
    article_count = min(NEWS_ARTICLE_COUNT, len(df_news))

    if article_count == 0:
        st.info("No recent news found for this ticker.")
        return

    for i in range(article_count):
        st.subheader(f'News {i + 1}')
        st.write(df_news['published'][i])
        st.write(df_news['title'][i])
        st.write(df_news['summary'][i])
        title_sentiment = df_news['sentiment_title'][i]
        st.write(f'Title Sentiment {title_sentiment}')
        news_sentiment = df_news['sentiment_summary'][i]
        st.write(f'News Sentiment {news_sentiment}')


def render_tabs(data, ticker):
    """Create the three tabs and render each one's content."""
    pricing_data, fundamental_data, news = st.tabs(
        ["Pricing Data", "Fundamental Data", "Recent News"]
    )

    with pricing_data:
        render_pricing_tab(data)

    with fundamental_data:
        render_fundamental_tab(ticker)

    with news:
        render_news_tab(ticker)
