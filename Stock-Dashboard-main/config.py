"""
config.py
---------
Centralized configuration for the Stock Market Dashboard.

Keeping constants and the API key in one place makes the app easier to
maintain, and makes it simple to swap the hardcoded key for a proper
secret later without touching the rest of the code.
"""

import os

import streamlit as st

# --- Alpha Vantage API Key --------------------------------------------------
# The key is resolved in this order:
#   1. Streamlit secrets  -> st.secrets["ALPHA_VANTAGE_API_KEY"]
#      (.streamlit/secrets.toml locally, or the Secrets editor on
#       Streamlit Community Cloud). This is the recommended option.
#   2. The ALPHA_VANTAGE_API_KEY environment variable.
#   3. LEGACY_FALLBACK_KEY, kept only so existing local checkouts keep
#      working. That key was committed to a public repo, so it is shared
#      by every copy of this app and its 25 requests/day are used up
#      almost immediately. Rotate it and use option 1 or 2 instead.
LEGACY_FALLBACK_KEY = "C19DL6AV8XVIFFR0"


def _load_api_key():
    """Resolve the Alpha Vantage key from secrets, env, then the legacy default."""
    try:
        key = st.secrets.get("ALPHA_VANTAGE_API_KEY")
    except Exception:
        # No secrets file configured, or not running inside Streamlit.
        key = None

    if key:
        return str(key).strip()

    return os.environ.get("ALPHA_VANTAGE_API_KEY", LEGACY_FALLBACK_KEY).strip()


ALPHA_VANTAGE_API_KEY = _load_api_key()

# --- Defaults ---------------------------------------------------------------
DEFAULT_TICKER = "AAPL"
DEFAULT_LOOKBACK_DAYS = 30   # how many days back the default "Start Date" goes

# Number of news articles to display in the "Recent News" tab
NEWS_ARTICLE_COUNT = 15

# --- Rate limiting / caching ------------------------------------------------
# Alpha Vantage's free tier allows ~1 request/second and 25 requests/day.
# We keep at least this many seconds between requests so the three
# fundamental-data calls never arrive as a burst.
ALPHA_VANTAGE_MIN_INTERVAL = 1.2

# How long fetched fundamentals are reused before hitting the API again.
# Annual statements barely change, so a day is plenty and keeps the app
# well inside the free quota (3 requests per ticker per day).
FUNDAMENTALS_CACHE_TTL = 24 * 60 * 60

# News headlines are cheap to re-read but the RSS feed is slow, so cache
# them for a shorter window.
NEWS_CACHE_TTL = 15 * 60

# Price data: short cache so the chart stays near-live but reruns don't
# re-download the same range on every click (Yahoo throttles that).
PRICE_CACHE_TTL = 60
