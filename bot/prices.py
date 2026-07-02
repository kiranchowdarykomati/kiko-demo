"""
bot/prices.py — Live Price Fetching & Technical Analysis
=========================================================
All yfinance calls are centralized here so the rest of the bot never imports
yfinance directly.  This makes it easy to swap the data provider in the future.

Key design decisions:
  - Per-ticker price cache (60-second TTL) prevents repeated network round-trips
    when several commands or routines fire within the same request cycle.
    Each ticker is cached independently so overlapping ticker sets share data
    (e.g., /portfolio and /rebalance in quick succession reuse the same prices).
  - check_limit_alerts() accepts optional pre-computed limits so callers that
    already computed GBM limits don't pay for the math twice.
  - Volatility helpers (calculate_historical_volatility / calculate_all_volatilities)
    are used by update_sigmas.py for the quarterly sigma recalculation; they are
    NOT called during normal bot operation.
"""

import time
import yfinance as yf
from datetime import datetime
from config.settings import OWNED_TICKERS, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS
from bot.calculations import calculate_gbm_limits

# ─────────────────────────────────────────────────────────────────────────────
# PRICE CACHE
#
# Structure: {ticker: {"price": float, "ts": float}}
# Entries expire after _CACHE_TTL seconds.  The cache is module-level (process-
# scoped), so it persists across Telegram updates within the same bot process.
# It is intentionally NOT thread-safe because the Telegram bot event loop is
# single-threaded (asyncio).
# ─────────────────────────────────────────────────────────────────────────────

_ticker_cache: dict = {}
_CACHE_TTL = 60  # seconds — short enough for intra-request reuse, long enough to matter


def get_price(ticker: str) -> float:
    """Fetch the most recent closing price for a single ticker via yfinance.

    This is the fallback used when the bulk download fails for a specific ticker.
    It always hits the network — use get_all_prices() for cached bulk fetches.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA").

    Returns:
        Closing price rounded to 2 decimal places, or 0.0 on any error.
    """
    try:
        t    = yf.Ticker(ticker)
        data = t.history(period="1d")
        if data.empty:
            return 0.0
        return round(float(data["Close"].iloc[-1]), 2)
    except Exception as e:
        print(f"Price fetch error for {ticker}: {e}")
        return 0.0


def get_all_prices(tickers: list) -> dict:
    """Fetch current prices for multiple tickers, using the per-ticker cache.

    Splits tickers into cached (still fresh) and stale/uncached groups.
    Only the stale group is sent to yfinance as a bulk download, which is
    significantly faster than N individual Ticker.history() calls.

    Cache TTL is _CACHE_TTL seconds (default 60s).  A ticker fetched at 9:35 AM
    will be returned from cache for any request up to 9:36 AM, then re-fetched.

    Args:
        tickers: List of ticker symbols to price.

    Returns:
        {ticker: price} for every ticker requested.
        Missing/errored tickers fall back to get_price() (single fetch).
    """
    now     = time.time()
    prices  = {}
    need_fetch = []

    for ticker in tickers:
        entry = _ticker_cache.get(ticker)
        if entry and now - entry["ts"] < _CACHE_TTL:
            prices[ticker] = entry["price"]
        else:
            need_fetch.append(ticker)

    if need_fetch:
        fetched = {}
        try:
            raw = yf.download(
                need_fetch,
                period="1d",
                group_by="ticker",
                auto_adjust=True,
                progress=False
            )
            for ticker in need_fetch:
                try:
                    # yfinance flattens the column hierarchy when only one ticker is
                    # requested, so single-ticker downloads need a different accessor.
                    if len(need_fetch) == 1:
                        price = float(raw["Close"].iloc[-1])
                    else:
                        price = float(raw[ticker]["Close"].iloc[-1])
                    fetched[ticker] = round(price, 2)
                except Exception:
                    fetched[ticker] = get_price(ticker)
        except Exception as e:
            print(f"Bulk price fetch error: {e}")
            for ticker in need_fetch:
                fetched[ticker] = get_price(ticker)

        fetch_time = time.time()
        for ticker, price in fetched.items():
            _ticker_cache[ticker] = {"price": price, "ts": fetch_time}
            prices[ticker] = price

    return prices


def get_all_ma50s(tickers: list) -> dict:
    """Fetch the 50-day simple moving average for a list of tickers in one round-trip.

    Downloads 3 months of daily data (≈65 trading days) via a single bulk yfinance
    call and computes MA50 from the closing prices.  Tickers with fewer than 50
    valid trading days are omitted so callers can safely fall back to spot price.

    Used as the anchor_prices argument to calculate_gbm_limits() so that GBM limits
    track the medium-term trend rather than reacting to daily price noise.

    Args:
        tickers: List of ticker symbols.

    Returns:
        {ticker: ma50} — only tickers with sufficient data are included.
    """
    if not tickers:
        return {}
    try:
        raw = yf.download(
            tickers,
            period="3mo",
            group_by="ticker",
            auto_adjust=True,
            progress=False
        )
        ma50s = {}
        for ticker in tickers:
            try:
                close = raw["Close"] if len(tickers) == 1 else raw[ticker]["Close"]
                valid = close.dropna()
                if len(valid) >= 50:
                    ma50s[ticker] = round(float(valid.rolling(50).mean().iloc[-1]), 2)
            except Exception:
                pass
        return ma50s
    except Exception as e:
        print(f"MA50 bulk fetch error: {e}")
        return {}


def get_technicals(ticker: str) -> dict:
    """Fetch technical indicators for a single ticker using 1 year of daily data.

    Computes:
      - 50-day and 200-day simple moving averages
      - 14-period RSI (Wilder's method via rolling mean of gains/losses)
      - Simple trend classification: Bullish / Bearish / Mixed

    Trend logic:
        Bullish = above both 50MA and 200MA
        Bearish = below both 50MA and 200MA
        Mixed   = above one, below the other

    Args:
        ticker: Stock ticker symbol.

    Returns:
        {
            "ticker":      str,
            "price":       float  — last close price,
            "ma50":        float  — 50-day MA,
            "ma200":       float or None  — 200-day MA (None if < 200 days of data),
            "rsi":         float  — 14-period RSI,
            "above_50ma":  bool,
            "above_200ma": bool or None,
            "trend":       str    — "Bullish" | "Bearish" | "Mixed"
        }
        Returns {"error": str} on failure or insufficient data.
    """
    try:
        t    = yf.Ticker(ticker)
        hist = t.history(period="1y")

        if hist.empty or len(hist) < 50:
            return {"error": "Insufficient data"}

        close = hist["Close"]
        price = round(float(close.iloc[-1]), 2)

        ma50  = round(float(close.rolling(50).mean().iloc[-1]), 2)
        ma200 = round(float(close.rolling(200).mean().iloc[-1]), 2) if len(close) >= 200 else None

        # RSI: average gain / average loss over 14 periods
        delta = close.diff()
        gain  = delta.where(delta > 0, 0).rolling(14).mean()
        loss  = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs    = gain / loss
        rsi   = round(float(100 - (100 / (1 + rs.iloc[-1]))), 1)

        above_50ma  = price > ma50
        above_200ma = price > ma200 if ma200 else None

        trend = (
            "Bullish" if above_50ma and above_200ma else
            "Bearish" if not above_50ma and not above_200ma else
            "Mixed"
        )

        return {
            "ticker":      ticker,
            "price":       price,
            "ma50":        ma50,
            "ma200":       ma200,
            "rsi":         rsi,
            "above_50ma":  above_50ma,
            "above_200ma": above_200ma,
            "trend":       trend,
        }
    except Exception as e:
        return {"error": str(e)}


def check_limit_alerts(prices: dict, buy_limits: dict = None, sell_limits: dict = None) -> list:
    """Identify tickers whose prices are within 3% of a GBM buy or sell limit.

    Alerts fire when:
        BUY  alert: (price − buy_limit)  / price ≤ 3%  (price approaching the limit from above)
        SELL alert: (sell_limit − price) / price ≤ 3%  (price approaching the limit from below)

    Pass pre-computed buy_limits/sell_limits to avoid recalculating GBM math when
    the caller already has them (e.g., routine_pre_market, routine_market_open).
    If either argument is omitted, limits are computed internally.

    Args:
        prices:      {ticker: current_price} from get_all_prices().
        buy_limits:  Optional pre-computed {ticker: buy_limit} from calculate_gbm_limits().
        sell_limits: Optional pre-computed {ticker: sell_limit} from calculate_gbm_limits().

    Returns:
        List of alert dicts, each containing:
            "type":         "BUY" or "SELL",
            "ticker":       str,
            "limit":        float  — the GBM limit price,
            "price":        float  — current market price,
            "distance_pct": float  — % distance between price and limit,
            "message":      str    — formatted string ready for Telegram
    """
    if buy_limits is None or sell_limits is None:
        buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS)

    alerts = []

    for ticker, limit in buy_limits.items():
        price = prices.get(ticker, 0)
        if price == 0:
            continue
        distance_pct = ((price - limit) / price) * 100
        if distance_pct <= 3.0:
            alerts.append({
                "type":         "BUY",
                "ticker":       ticker,
                "limit":        limit,
                "price":        price,
                "distance_pct": round(distance_pct, 1),
                "message":      f"🟢 {ticker} near BUY limit ${limit} (currently ${price}, {distance_pct:.1f}% away)"
            })

    for ticker, limit in sell_limits.items():
        price = prices.get(ticker, 0)
        if price == 0:
            continue
        distance_pct = ((limit - price) / price) * 100
        if distance_pct <= 3.0:
            alerts.append({
                "type":         "SELL",
                "ticker":       ticker,
                "limit":        limit,
                "price":        price,
                "distance_pct": round(distance_pct, 1),
                "message":      f"🔴 {ticker} near SELL limit ${limit} (currently ${price}, {distance_pct:.1f}% away)"
            })

    return alerts


def get_analyst_targets(tickers: list) -> dict:
    """Fetch Wall Street analyst price targets from yfinance info metadata.

    Used by /limits as a sanity check alongside GBM-derived limits:
      - Analyst low  → compared against our BUY  limit (are they in the same ballpark?)
      - Analyst mean → compared against our SELL limit

    This call is NOT cached because analyst targets change infrequently and
    the /limits command is rarely called in rapid succession.

    Args:
        tickers: List of ticker symbols.

    Returns:
        {ticker: {"low": float|None, "mean": float|None, "high": float|None}}
        Any unavailable target is None.
    """
    targets = {}
    for ticker in tickers:
        try:
            info = yf.Ticker(ticker).info
            low  = info.get("targetLowPrice")
            mean = info.get("targetMeanPrice")
            high = info.get("targetHighPrice")
            targets[ticker] = {
                "low":  round(low,  2) if low  else None,
                "mean": round(mean, 2) if mean else None,
                "high": round(high, 2) if high else None,
            }
        except Exception:
            targets[ticker] = {}
    return targets


def get_day_change(ticker: str) -> dict:
    """Compute today's price change for a ticker by comparing the last two closes.

    Fetches 2 days of history so that even before the current session closes
    we can measure the overnight / intraday move from yesterday's close.

    Args:
        ticker: Stock ticker symbol.

    Returns:
        {
            "price":      float  — most recent close,
            "change":     float  — dollar change from previous close,
            "change_pct": float  — percentage change,
            "emoji":      str    — "🟢" (positive) or "🔴" (negative)
        }
        Returns {"change": 0, "change_pct": 0} on error or insufficient data.
    """
    try:
        t    = yf.Ticker(ticker)
        hist = t.history(period="2d")
        if len(hist) < 2:
            return {"change": 0, "change_pct": 0}
        prev_close = float(hist["Close"].iloc[-2])
        curr_close = float(hist["Close"].iloc[-1])
        change     = round(curr_close - prev_close, 2)
        change_pct = round(((curr_close - prev_close) / prev_close) * 100, 2)
        return {
            "price":      round(curr_close, 2),
            "change":     change,
            "change_pct": change_pct,
            "emoji":      "🟢" if change >= 0 else "🔴",
        }
    except Exception as e:
        return {"change": 0, "change_pct": 0, "error": str(e)}


def get_precious_metals_snapshot() -> dict:
    """Fetch gold/silver spot proxies and overnight moves for macro news context.

    Uses COMEX futures (GC=F, SI=F) as spot proxies and GLD/SLV ETFs for
    fund-flow context.  Day-change is measured from the prior session close.

    Returns:
        {
            "gold_spot":    {"label": str, "price": float, "change_pct": float, "emoji": str},
            "silver_spot":  {...},
            "gld":          {...},
            "slv":          {...},
            "formatted":    str  — multi-line summary for prompt injection
        }
    """
    labels = {
        "GC=F": "Gold (GC=F)",
        "SI=F": "Silver (SI=F)",
        "GLD":  "GLD ETF",
        "SLV":  "SLV ETF",
    }
    keys = ["gold_spot", "silver_spot", "gld", "slv"]
    tickers = ["GC=F", "SI=F", "GLD", "SLV"]

    result = {}
    lines = []
    for key, ticker in zip(keys, tickers):
        chg = get_day_change(ticker)
        price = chg.get("price", 0)
        change_pct = chg.get("change_pct", 0)
        emoji = chg.get("emoji", "")
        entry = {
            "label": labels[ticker],
            "price": price,
            "change": chg.get("change", 0),
            "change_pct": change_pct,
            "emoji": emoji,
        }
        result[key] = entry
        if price > 0:
            lines.append(
                f"{entry['label']}: ${price:,.2f} ({change_pct:+.2f}% overnight) {emoji}"
            )
        else:
            lines.append(f"{entry['label']}: unavailable")

    result["formatted"] = "\n".join(lines)
    return result


def calculate_historical_volatility(ticker: str, period: str = "2y") -> float:
    """Calculate annualized historical volatility for a single ticker.

    Method:
      1. Download `period` of daily OHLCV data via yfinance.
      2. Compute daily log returns: r_t = (price_t / price_{t-1}) − 1
      3. Standard deviation of daily returns: σ_daily = std(r_t)
      4. Annualize: σ_annual = σ_daily × √252

    This σ_annual value is stored in BUY_LIMIT_SIGMAS and drives the GBM limits.
    It is recomputed quarterly via update_sigmas.py.

    Args:
        ticker: Stock ticker symbol.
        period: yfinance period string (e.g., "2y", "1y", "5y").

    Returns:
        Annualized volatility as a decimal (e.g., 0.30 for 30%).
        Returns 0.0 on error or if fewer than 30 trading days of data exist.
    """
    try:
        import numpy as np

        t    = yf.Ticker(ticker)
        hist = t.history(period=period)

        if hist.empty or len(hist) < 30:
            return 0.0

        close_prices   = hist["Close"]
        daily_returns  = close_prices.pct_change().dropna()

        if len(daily_returns) < 30:
            return 0.0

        daily_volatility     = daily_returns.std()
        annualized_volatility = daily_volatility * np.sqrt(252)  # 252 trading days/year

        return round(float(annualized_volatility), 4)

    except Exception as e:
        print(f"Volatility calculation error for {ticker}: {e}")
        return 0.0


def calculate_all_volatilities(tickers: list, period: str = "2y") -> dict:
    """Calculate annualized historical volatility for a list of tickers.

    Iterates sequentially (one yfinance call per ticker) because there is no
    efficient bulk API for historical OHLCV across many tickers simultaneously.

    Args:
        tickers: List of ticker symbols.
        period:  yfinance period string; "2y" captures two full market cycles.

    Returns:
        {ticker: annualized_volatility} where volatility is a decimal (e.g., 0.48).
        Tickers that failed return 0.0.
    """
    volatilities = {}
    for ticker in tickers:
        volatilities[ticker] = calculate_historical_volatility(ticker, period)
    return volatilities
