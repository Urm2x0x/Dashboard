# Real-Time Stock Market Dashboard

A Streamlit dashboard that shows a stock's price chart, daily price
movement stats, fundamentals, and recent news/sentiment for any ticker.

## Project structure

```
app.py              Entry point — wires everything together, run this file
config.py           Constants, caching/rate-limit settings, Alpha Vantage key
data_loader.py      Fetches price data from yfinance (cached)
fundamentals.py     Fetches annual statements, with caching + rate limiting
charts.py           Draws the main charts (line chart + new candlestick chart)
tabs.py             Builds the Pricing Data / Fundamental Data / Recent News tabs
requirements.txt    Python dependencies
```

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Alpha Vantage API key

Fundamentals come from Alpha Vantage, which needs a free API key. The key
is read from, in order:

1. `st.secrets["ALPHA_VANTAGE_API_KEY"]` — create
   `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example`, or
   use the Secrets editor on Streamlit Community Cloud;
2. the `ALPHA_VANTAGE_API_KEY` environment variable;
3. a legacy fallback key that was committed to this repo earlier.

Use option 1 or 2. The legacy key is public, so its free quota is shared
with every copy of this app and runs out almost immediately.

## Notes

- Alpha Vantage's free tier allows **1 request/second and 25 requests/day**.
  A full fundamentals load needs three requests, so `fundamentals.py`:
  - caches each ticker's statements for 24h (`FUNDAMENTALS_CACHE_TTL`), so
    reruns and other visitors don't re-spend the quota;
  - spaces requests at least 1.2s apart (`ALPHA_VANTAGE_MIN_INTERVAL`) and
    retries when the per-second limit is hit;
  - falls back to Yahoo Finance when the daily quota is gone, so the tab
    still shows data instead of an error.
- Price data is cached for 60s (`PRICE_CACHE_TTL`) to keep the chart
  near-live without re-downloading on every click.
- `stocknews`'s RSS feed availability can vary by ticker; a lightly
  traded or delisted ticker may return few or no articles.
