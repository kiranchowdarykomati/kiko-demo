# bot/prices.py
# Fetches live prices via yfinance

import yfinance as yf
from datetime import datetime
from config.settings import OWNED_TICKERS, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS
from bot.calculations import calculate_gbm_limits

def get_price(ticker: str) -> float:
    """Get current price for a single ticker."""
    try:
        t = yf.Ticker(ticker)
        data = t.history(period="1d")
        if data.empty:
            return 0.0
        return round(float(data["Close"].iloc[-1]), 2)
    except Exception as e:
        print(f"Price fetch error for {ticker}: {e}")
        return 0.0

def get_all_prices(tickers: list) -> dict:
    """Fetch prices for multiple tickers at once. Returns {ticker: price}."""
    prices = {}
    try:
        raw = yf.download(
            tickers,
            period="1d",
            group_by="ticker",
            auto_adjust=True,
            progress=False
        )
        for ticker in tickers:
            try:
                if len(tickers) == 1:
                    price = float(raw["Close"].iloc[-1])
                else:
                    price = float(raw[ticker]["Close"].iloc[-1])
                prices[ticker] = round(price, 2)
            except:
                prices[ticker] = get_price(ticker)
    except Exception as e:
        print(f"Bulk price fetch error: {e}")
        for ticker in tickers:
            prices[ticker] = get_price(ticker)
    return prices

def get_technicals(ticker: str) -> dict:
    """Get basic technicals: RSI, 50MA, 200MA, price."""
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="1y")

        if hist.empty or len(hist) < 50:
            return {"error": "Insufficient data"}

        close = hist["Close"]
        price = round(float(close.iloc[-1]), 2)

        # Moving averages
        ma50 = round(float(close.rolling(50).mean().iloc[-1]), 2)
        ma200 = round(float(close.rolling(200).mean().iloc[-1]), 2) if len(close) >= 200 else None

        # RSI calculation
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = round(float(100 - (100 / (1 + rs.iloc[-1]))), 1)

        # Price vs MAs
        above_50ma = price > ma50
        above_200ma = price > ma200 if ma200 else None

        # Simple trend
        trend = "Bullish" if above_50ma and above_200ma else \
                "Bearish" if not above_50ma and not above_200ma else \
                "Mixed"

        return {
            "ticker": ticker,
            "price": price,
            "ma50": ma50,
            "ma200": ma200,
            "rsi": rsi,
            "above_50ma": above_50ma,
            "above_200ma": above_200ma,
            "trend": trend,
        }
    except Exception as e:
        return {"error": str(e)}

def check_limit_alerts(prices: dict) -> list:
    """Check if any prices are near buy/sell limits. Returns alert list."""
    buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS)
    alerts = []

    for ticker, limit in buy_limits.items():
        price = prices.get(ticker, 0)
        if price == 0:
            continue
        distance_pct = ((price - limit) / price) * 100
        if distance_pct <= 3.0:
            alerts.append({
                "type": "BUY",
                "ticker": ticker,
                "limit": limit,
                "price": price,
                "distance_pct": round(distance_pct, 1),
                "message": f"🟢 {ticker} near BUY limit ${limit} (currently ${price}, {distance_pct:.1f}% away)"
            })

    for ticker, limit in sell_limits.items():
        price = prices.get(ticker, 0)
        if price == 0:
            continue
        distance_pct = ((limit - price) / price) * 100
        if distance_pct <= 3.0:
            alerts.append({
                "type": "SELL",
                "ticker": ticker,
                "limit": limit,
                "price": price,
                "distance_pct": round(distance_pct, 1),
                "message": f"🔴 {ticker} near SELL limit ${limit} (currently ${price}, {distance_pct:.1f}% away)"
            })

    return alerts

def get_analyst_targets(tickers: list) -> dict:
    """Fetch analyst price targets (low/mean/high) for each ticker via yfinance."""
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
    """Get today's price change for a ticker."""
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="2d")
        if len(hist) < 2:
            return {"change": 0, "change_pct": 0}
        prev_close = float(hist["Close"].iloc[-2])
        curr_close = float(hist["Close"].iloc[-1])
        change = round(curr_close - prev_close, 2)
        change_pct = round(((curr_close - prev_close) / prev_close) * 100, 2)
        return {
            "price": round(curr_close, 2),
            "change": change,
            "change_pct": change_pct,
            "emoji": "🟢" if change >= 0 else "🔴"
        }
    except Exception as e:
        return {"change": 0, "change_pct": 0, "error": str(e)}

def calculate_historical_volatility(ticker: str, period: str = "2y") -> float:
    """Calculate annualized historical volatility for a ticker.

    Args:
        ticker: Stock ticker symbol
        period: Historical period to analyze ("1y", "2y", "5y", etc.)

    Returns:
        Annualized volatility as decimal (e.g., 0.30 for 30%)
        Returns 0.0 if insufficient data or error
    """
    try:
        import numpy as np

        # Fetch historical data
        t = yf.Ticker(ticker)
        hist = t.history(period=period)

        if hist.empty or len(hist) < 30:  # Need at least 30 days
            return 0.0

        # Calculate daily returns
        close_prices = hist["Close"]
        daily_returns = close_prices.pct_change().dropna()

        if len(daily_returns) < 30:
            return 0.0

        # Calculate standard deviation of daily returns
        daily_volatility = daily_returns.std()

        # Annualize volatility (252 trading days per year)
        annualized_volatility = daily_volatility * np.sqrt(252)

        return round(float(annualized_volatility), 4)

    except Exception as e:
        print(f"Volatility calculation error for {ticker}: {e}")
        return 0.0

def calculate_all_volatilities(tickers: list, period: str = "2y") -> dict:
    """Calculate historical volatilities for multiple tickers.

    Args:
        tickers: List of ticker symbols
        period: Historical period to analyze

    Returns:
        Dictionary mapping ticker to volatility (decimal)
    """
    volatilities = {}
    for ticker in tickers:
        vol = calculate_historical_volatility(ticker, period)
        volatilities[ticker] = vol
    return volatilities
