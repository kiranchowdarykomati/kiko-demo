"""
bot/compliance.py — 30-Day Trading Restriction Enforcement
============================================================
Implements a personal wash-sale-style rule:
  After a BUY  on ticker X → X cannot be SOLD for 30 calendar days.
  After a SELL on ticker X → X cannot be BOUGHT for 30 calendar days.

This is a self-imposed discipline rule (not a legal wash-sale requirement), but
the bot treats it as a hard block: /trade will refuse the order if the ticker is
within its lockout window.

ETF EXEMPTION:
  GLD and SIVR are permanently exempt from compliance.  ETFs can be traded freely
  regardless of recent activity.  See ETF_TICKERS in config/settings.py.

TRADE LOG FORMAT:
  The trade_log parameter accepted by every function in this module is a list of
  dicts loaded from GitHub (via github_sync.load_trade_log).  Each entry looks like:
      {"date": "2026-05-01", "action": "buy", "ticker": "NVDA", "shares": 5.0, ...}
  Only "date", "action", and "ticker" fields are used here.
"""

from datetime import datetime, timedelta
from config.settings import ETF_TICKERS, COMPLIANCE_DAYS


def is_etf(ticker: str) -> bool:
    """Return True if the ticker is in the ETF exempt list (GLD, SIVR).

    Case-insensitive comparison so "gld" and "GLD" both match.

    Args:
        ticker: Stock or ETF ticker symbol.

    Returns:
        True if the ticker is permanently exempt from compliance locks.
    """
    return ticker.upper() in {t.upper() for t in ETF_TICKERS}


def check_clearance(ticker: str, trade_log: list) -> dict:
    """Check whether a specific ticker is currently clear to trade.

    Logic:
      1. ETF → always cleared immediately.
      2. No prior trades for this ticker → cleared.
      3. Most recent trade is within the last COMPLIANCE_DAYS (30) days → BLOCKED.
      4. Most recent trade is older than 30 days → cleared, shows days since.

    Only the most recent trade for the ticker is evaluated; older trades are
    irrelevant once the most recent lockout has expired.

    Args:
        ticker:    Ticker symbol to check.
        trade_log: Full list of logged trades (from github_sync.load_trade_log).

    Returns:
        {
            "cleared":     bool  — True if the ticker can be traded now,
            "message":     str   — Human-readable result (Telegram-ready),
            "unlock_date": str or None  — "YYYY-MM-DD" when restriction lifts,
            "last_action": str   — "buy" or "sell" (only present when blocked),
            "days_left":   int   — days remaining in lockout (only when blocked)
        }
    """
    if is_etf(ticker):
        return {
            "cleared":     True,
            "message":     f"✅ {ticker} is an ETF — no compliance restrictions apply",
            "unlock_date": None,
        }

    ticker_trades = [
        t for t in trade_log
        if t.get("ticker", "").upper() == ticker.upper()
    ]

    if not ticker_trades:
        return {
            "cleared":     True,
            "message":     f"✅ {ticker} — No prior trades found. Clear to trade.",
            "unlock_date": None,
        }

    # Find the most recent trade to determine the active lockout window
    last_trade = sorted(
        ticker_trades,
        key=lambda x: datetime.strptime(x["date"], "%Y-%m-%d"),
        reverse=True
    )[0]

    last_date   = datetime.strptime(last_trade["date"], "%Y-%m-%d")
    unlock_date = last_date + timedelta(days=COMPLIANCE_DAYS)
    today       = datetime.now()
    days_since  = (today - last_date).days
    days_left   = COMPLIANCE_DAYS - days_since

    if days_left > 0:
        return {
            "cleared":     False,
            "message": (
                f"⛔ COMPLIANCE BLOCK — {ticker}\n"
                f"Last trade: {last_trade['action'].upper()} on {last_trade['date']}\n"
                f"Restriction lifts: {unlock_date.strftime('%b %d, %Y')}\n"
                f"Days remaining: {days_left}"
            ),
            "unlock_date": unlock_date.strftime("%Y-%m-%d"),
            "last_action": last_trade["action"],
            "days_left":   days_left,
        }

    return {
        "cleared":     True,
        "message": (
            f"✅ {ticker} — Clear to trade\n"
            f"Last trade was {days_since} days ago ({last_trade['action'].upper()} on {last_trade['date']})"
        ),
        "unlock_date": None,
    }


def get_all_restrictions(trade_log: list) -> list:
    """Return every ticker currently under an active 30-day restriction.

    Iterates the trade log newest-first, skips tickers already seen (so only the
    most recent trade per ticker determines the lockout), and skips ETFs.
    Only tickers with days_left > 0 are included in the result.

    Args:
        trade_log: Full list of logged trades (from github_sync.load_trade_log).

    Returns:
        List of restriction dicts, one per locked ticker:
        [
            {
                "ticker":     str,
                "action":     str  — "BUY" or "SELL" (the trade that created the lock),
                "trade_date": str  — "YYYY-MM-DD",
                "unlock_date":str  — "YYYY-MM-DD",
                "days_left":  int  — calendar days until the restriction lifts
            },
            ...
        ]
        Returns an empty list when all tickers are clear.
    """
    restrictions = []
    seen_tickers = set()

    sorted_trades = sorted(
        trade_log,
        key=lambda x: datetime.strptime(x["date"], "%Y-%m-%d"),
        reverse=True
    )

    for trade in sorted_trades:
        ticker = trade.get("ticker", "").upper()
        if ticker in seen_tickers or is_etf(ticker):
            continue

        seen_tickers.add(ticker)

        trade_date  = datetime.strptime(trade["date"], "%Y-%m-%d")
        unlock_date = trade_date + timedelta(days=COMPLIANCE_DAYS)
        today       = datetime.now()
        days_left   = (unlock_date - today).days

        if days_left > 0:
            restrictions.append({
                "ticker":     ticker,
                "action":     trade["action"].upper(),
                "trade_date": trade["date"],
                "unlock_date":unlock_date.strftime("%Y-%m-%d"),
                "days_left":  days_left,
            })

    return restrictions


def get_unlock_date(trade_date: str) -> str:
    """Calculate the compliance unlock date for a trade made on trade_date.

    Args:
        trade_date: ISO date string "YYYY-MM-DD" of the trade being logged.

    Returns:
        ISO date string "YYYY-MM-DD" for the day the restriction lifts
        (COMPLIANCE_DAYS calendar days after the trade date).
    """
    d      = datetime.strptime(trade_date, "%Y-%m-%d")
    unlock = d + timedelta(days=COMPLIANCE_DAYS)
    return unlock.strftime("%Y-%m-%d")
