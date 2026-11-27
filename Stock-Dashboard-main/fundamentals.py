"""
fundamentals.py
---------------
Fetches the annual balance sheet, income statement and cash flow
statements for a ticker.

Why this module exists
----------------------
Alpha Vantage's free tier allows 25 requests per day *and* rejects bursts
of more than roughly one request per second. The dashboard used to call
three Alpha Vantage endpoints back-to-back inside the tab body, so:

  * every Streamlit rerun (any widget interaction) fired three requests
    at the same moment, and the 2nd/3rd were refused with Alpha Vantage's
    "Information" message ("...spreading out your free API requests more
    sparingly (1 request per second)...");
  * a handful of interactions used up the 25 requests/day quota.

This module fixes that by:

  1. caching each ticker's statements with ``st.cache_data``, so reruns
     (and other visitors to the deployed app) don't touch the API again;
  2. serialising requests so at most one leaves per
     ``ALPHA_VANTAGE_MIN_INTERVAL`` seconds;
  3. retrying once or twice when the *per-second* limit is hit;
  4. falling back to Yahoo Finance (already used for price data) when the
     daily Alpha Vantage quota is gone, so the tab still shows data.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

import pandas as pd
import streamlit as st
import yfinance as yf
from alpha_vantage.fundamentaldata import FundamentalData

from config import (
    ALPHA_VANTAGE_API_KEY,
    ALPHA_VANTAGE_MIN_INTERVAL,
    FUNDAMENTALS_CACHE_TTL,
)

# Ticker -> (section heading, Alpha Vantage client method)
AV_ENDPOINTS = {
    "balance_sheet": ("Balance Sheet", "get_balance_sheet_annual"),
    "income_statement": ("Income Statement", "get_income_statement_annual"),
    "cash_flow": ("Cash Flow Statement", "get_cash_flow_annual"),
}

# Substrings that identify an Alpha Vantage throttle/quota response. The
# alpha_vantage wrapper raises ValueError with the raw "Information" or
# "Note" text, so this is how a rate limit is told apart from a bad ticker.
_RATE_LIMIT_MARKERS = (
    "spreading out your free api requests",
    "premium plans",
    "rate limit",
    "call frequency",
    "thank you for using alpha vantage",
)

# A per-second throttle ("...spreading out your free API requests more
# sparingly (1 request per second)...") is worth retrying; a used-up daily
# quota is not. The burst message also mentions "25 requests per day", so the
# burst markers have to be checked first.
_BURST_MARKERS = ("spreading out", "per second", "burst")
_DAILY_QUOTA_MARKERS = ("daily rate limit", "25 requests per day", "per day")


class AlphaVantageRateLimitError(RuntimeError):
    """Alpha Vantage refused a request because of its free-tier limits."""

    def __init__(self, message: str, retryable: bool):
        super().__init__(message)
        self.retryable = retryable  # True = per-second burst, False = daily quota


@dataclass
class FundamentalsBundle:
    """Everything the Fundamental Data tab needs to render one ticker."""

    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    source: str = ""
    notice: str | None = None
    error: str | None = None


# --- Request throttling -----------------------------------------------------
# Module-level state, so it is shared by every session in the process: the
# quota belongs to the API key, not to an individual browser session.
_request_lock = threading.Lock()
_last_request_at = 0.0


def _wait_for_rate_limit_slot():
    """Block until at least ALPHA_VANTAGE_MIN_INTERVAL has passed."""
    global _last_request_at
    with _request_lock:
        elapsed = time.monotonic() - _last_request_at
        if elapsed < ALPHA_VANTAGE_MIN_INTERVAL:
            time.sleep(ALPHA_VANTAGE_MIN_INTERVAL - elapsed)
        _last_request_at = time.monotonic()


def _as_rate_limit_error(message: str) -> AlphaVantageRateLimitError | None:
    """Classify an Alpha Vantage error message, or return None if it isn't one."""
    lowered = message.lower()
    if not any(marker in lowered for marker in _RATE_LIMIT_MARKERS):
        return None

    # Order matters: the burst message also mentions the daily quota.
    if any(marker in lowered for marker in _BURST_MARKERS):
        retryable = True
    elif any(marker in lowered for marker in _DAILY_QUOTA_MARKERS):
        retryable = False
    else:
        retryable = True  # unknown limit: a retry or two is cheap, then give up

    return AlphaVantageRateLimitError(message, retryable=retryable)


def _av_request(method_name: str, ticker: str, attempts: int = 3):
    """Call one Alpha Vantage endpoint, backing off if it gets throttled."""
    fd = FundamentalData(ALPHA_VANTAGE_API_KEY, output_format="pandas")
    last_error: AlphaVantageRateLimitError | None = None

    for attempt in range(1, attempts + 1):
        _wait_for_rate_limit_slot()
        try:
            report, _meta = getattr(fd, method_name)(ticker)
            return report
        except ValueError as exc:
            last_error = _as_rate_limit_error(str(exc))
            if last_error is None:
                raise  # Not a rate limit: bad ticker, malformed response, ...
            if not last_error.retryable or attempt == attempts:
                raise last_error from exc
            # Per-second burst limit: pause, then try again.
            time.sleep(ALPHA_VANTAGE_MIN_INTERVAL * attempt)

    raise last_error  # pragma: no cover - loop always returns or raises


# --- Response shaping -------------------------------------------------------
def _shape_av_report(report: pd.DataFrame) -> pd.DataFrame:
    """
    Turn Alpha Vantage's report frame into a readable table.

    The API returns one row per fiscal year and one column per field. We
    transpose it so each row is a line item, then drop the two metadata
    rows (``fiscalDateEnding`` / ``reportedCurrency``) and use the fiscal
    dates as the column headers.
    """
    table = report.T
    if table.empty or len(table) < 3:
        raise ValueError("Alpha Vantage returned an empty report.")

    table.columns = table.iloc[0]
    table.columns.name = None  # drop the "fiscalDateEnding" axis label
    table = table.iloc[2:]
    table.index.name = None
    return table


def _shape_yahoo_report(frame: pd.DataFrame | None) -> pd.DataFrame:
    """Normalise a yfinance statement into the same orientation as AV's."""
    if frame is None or frame.empty:
        raise ValueError("Yahoo Finance returned no data.")

    table = frame.copy()
    table.columns = [
        column.strftime("%Y-%m-%d") if hasattr(column, "strftime") else str(column)
        for column in table.columns
    ]
    table.index.name = None
    return table


def _yahoo_statements(ticker: str) -> dict[str, pd.DataFrame]:
    """Fetch all three statements from Yahoo Finance (no API key needed)."""
    stock = yf.Ticker(ticker)
    return {
        "balance_sheet": stock.balance_sheet,
        "income_statement": stock.income_stmt,
        "cash_flow": stock.cashflow,
    }


def _rate_limit_reason(exc: AlphaVantageRateLimitError) -> str:
    """Describe an Alpha Vantage limit without its marketing boilerplate."""
    if exc.retryable:
        return (
            "Alpha Vantage is throttling requests (its free tier allows about "
            "one request per second)."
        )
    return "The Alpha Vantage free-tier quota (25 requests/day) for this app's key is used up."


def _rate_limit_advice(exc: AlphaVantageRateLimitError) -> str:
    if exc.retryable:
        return "Please try again in a few seconds."
    return "Add your own key to .streamlit/secrets.toml to use Alpha Vantage."


# --- Public API -------------------------------------------------------------
@st.cache_data(ttl=FUNDAMENTALS_CACHE_TTL, show_spinner="Loading fundamental data…")
def load_fundamentals(ticker: str) -> FundamentalsBundle:
    """
    Load the three annual statements for ``ticker``.

    Never raises: problems are reported through ``FundamentalsBundle.error``
    or ``.notice`` so the UI can show a friendly message, and the result is
    cached so a failing call isn't repeated on every rerun.
    """
    ticker = (ticker or "").strip().upper()
    if not ticker:
        return FundamentalsBundle(error="No ticker provided.")

    if not ALPHA_VANTAGE_API_KEY:
        return _yahoo_only(
            ticker,
            notice=(
                "No Alpha Vantage API key is configured, so fundamentals are "
                "coming from Yahoo Finance."
            ),
        )

    av_tables: dict[str, pd.DataFrame] = {}
    problems: list[AlphaVantageRateLimitError] = []
    other_errors: list[str] = []

    for key, (title, method_name) in AV_ENDPOINTS.items():
        try:
            av_tables[key] = _shape_av_report(_av_request(method_name, ticker))
        except AlphaVantageRateLimitError as exc:
            problems.append(exc)
        except Exception as exc:  # invalid ticker, empty report, network, ...
            other_errors.append(f"{title}: {exc}")

    # Fast path: everything came from Alpha Vantage.
    if len(av_tables) == len(AV_ENDPOINTS):
        return FundamentalsBundle(tables=av_tables, source="Alpha Vantage")

    # Something was refused or unavailable -> top up from Yahoo Finance.
    tables = dict(av_tables)
    missing = [key for key in AV_ENDPOINTS if key not in tables]

    try:
        yahoo_raw = _yahoo_statements(ticker)
    except Exception:
        yahoo_raw = {}

    for key in missing:
        try:
            tables[key] = _shape_yahoo_report(yahoo_raw.get(key))
        except Exception:
            continue

    if not tables:
        details = " ".join(other_errors)
        if problems:
            details = f"{details} {_rate_limit_reason(problems[0])} " \
                      f"{_rate_limit_advice(problems[0])}".strip()
        return FundamentalsBundle(
            error=f"Couldn't load fundamental data for '{ticker}'. {details}".strip()
        )

    notes: list[str] = []
    if problems:
        notes.append(f"{_rate_limit_reason(problems[0])} Data is shown from Yahoo Finance instead.")
    if other_errors:
        notes.append(" ".join(other_errors))

    return FundamentalsBundle(
        tables=tables,
        source="Alpha Vantage + Yahoo Finance" if av_tables else "Yahoo Finance",
        notice=" ".join(notes) or None,
    )


def _yahoo_only(ticker: str, notice: str) -> FundamentalsBundle:
    """Build a bundle using Yahoo Finance only."""
    try:
        yahoo_raw = _yahoo_statements(ticker)
    except Exception as exc:
        return FundamentalsBundle(error=f"Couldn't load fundamental data for '{ticker}': {exc}")

    tables: dict[str, pd.DataFrame] = {}
    for key in AV_ENDPOINTS:
        try:
            tables[key] = _shape_yahoo_report(yahoo_raw.get(key))
        except Exception:
            continue

    if not tables:
        return FundamentalsBundle(error=f"No fundamental data found for '{ticker}'.")

    return FundamentalsBundle(tables=tables, source="Yahoo Finance", notice=notice)
