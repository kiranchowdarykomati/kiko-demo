# bot/compliance.py
# Handles 30-day trading restriction rules

from datetime import datetime, timedelta
from config.settings import ETF_TICKERS, COMPLIANCE_DAYS

def is_etf(ticker: str) -> bool:
    return ticker.upper() in {t.upper() for t in ETF_TICKERS}

def check_clearance(ticker: str, trade_log: list) -> dict:
    """
    Check if a ticker is clear to trade.
    Returns dict with: cleared (bool), message (str), unlock_date (str or None)
    """

    # Step 1: ETF check — always exempt
    if is_etf(ticker):
        return {
            "cleared": True,
            "message": f"✅ {ticker} is an ETF — no compliance restrictions apply",
            "unlock_date": None
        }

    # Step 2: Find last trade for this ticker
    ticker_trades = [
        t for t in trade_log
        if t.get("ticker", "").upper() == ticker.upper()
    ]

    if not ticker_trades:
        return {
            "cleared": True,
            "message": f"✅ {ticker} — No prior trades found. Clear to trade.",
            "unlock_date": None
        }

    # Step 3: Get most recent trade
    last_trade = sorted(
        ticker_trades,
        key=lambda x: datetime.strptime(x["date"], "%Y-%m-%d"),
        reverse=True
    )[0]

    last_date = datetime.strptime(last_trade["date"], "%Y-%m-%d")
    unlock_date = last_date + timedelta(days=COMPLIANCE_DAYS)
    today = datetime.now()
    days_since = (today - last_date).days
    days_left = COMPLIANCE_DAYS - days_since

    # Step 4: Check if restriction still active
    if days_left > 0:
        return {
            "cleared": False,
            "message": (
                f"⛔ COMPLIANCE BLOCK — {ticker}\n"
                f"Last trade: {last_trade['action'].upper()} on {last_trade['date']}\n"
                f"Restriction lifts: {unlock_date.strftime('%b %d, %Y')}\n"
                f"Days remaining: {days_left}"
            ),
            "unlock_date": unlock_date.strftime("%Y-%m-%d"),
            "last_action": last_trade["action"],
            "days_left": days_left
        }

    return {
        "cleared": True,
        "message": (
            f"✅ {ticker} — Clear to trade\n"
            f"Last trade was {days_since} days ago ({last_trade['action'].upper()} on {last_trade['date']})"
        ),
        "unlock_date": None
    }

def get_all_restrictions(trade_log: list) -> list:
    """Return list of all currently active restrictions."""
    restrictions = []
    seen_tickers = set()

    sorted_trades = sorted(
        trade_log,
        key=lambda x: datetime.strptime(x["date"], "%Y-%m-%d"),
        reverse=True
    )

    for trade in sorted_trades:
        ticker = trade.get("ticker", "").upper()
        if ticker in seen_tickers:
            continue
        if is_etf(ticker):
            continue

        seen_tickers.add(ticker)
        trade_date = datetime.strptime(trade["date"], "%Y-%m-%d")
        unlock_date = trade_date + timedelta(days=COMPLIANCE_DAYS)
        today = datetime.now()
        days_left = (unlock_date - today).days

        if days_left > 0:
            restrictions.append({
                "ticker": ticker,
                "action": trade["action"].upper(),
                "trade_date": trade["date"],
                "unlock_date": unlock_date.strftime("%Y-%m-%d"),
                "days_left": days_left
            })

    return restrictions

def get_unlock_date(trade_date: str) -> str:
    """Calculate unlock date from trade date string (YYYY-MM-DD)."""
    d = datetime.strptime(trade_date, "%Y-%m-%d")
    unlock = d + timedelta(days=COMPLIANCE_DAYS)
    return unlock.strftime("%Y-%m-%d")
