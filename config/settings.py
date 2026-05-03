# config/settings.py
# KiKo Configuration

import os
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────
# SECRETS — loaded from .env
# ─────────────────────────────────────────

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")
GITHUB_BRANCH = "main"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ─────────────────────────────────────────
# PORTFOLIO CONSTANTS — DO NOT CHANGE
# ─────────────────────────────────────────

GOAL_AMOUNT = 1_000_000
GOAL_DATE = "2035-12-31"
CAGR_FLOOR    = 16.8   # Minimum  — $1,008,040
CAGR_TARGET   = 18.0   # Primary  — $1,121,288
CAGR_STRETCH  = 20.0   # Stretch  — $1,339,246
REQUIRED_CAGR = CAGR_TARGET  # Used in calculations
MONTHLY_CONTRIBUTION = 1500
CONTRIBUTION_START = "2026-01-01"
CONTRIBUTION_END = "2030-12-31"
MAX_POSITIONS = 15
MAX_POSITION_PCT = 20.0
MIN_POSITION_PCT = 1.0
REBALANCE_TRIGGER_PCT = 5.0
COMPLIANCE_DAYS = 30
BASELINE_VALUE = 125000

# ─────────────────────────────────────────
# TICKERS
# ─────────────────────────────────────────

OWNED_TICKERS = [
    "MSFT", "TSM", "VRT", "ASML", "MRVL",
    "GOOGL", "MPLX", "ISRG", "AMZN", "CVX",
    "BRK-B", "NVDA", "CRWD", "SIVR", "EME"
]

ETF_TICKERS = ["GLD", "SIVR"]  # Exempt from compliance rules

WATCHLIST_TICKERS = ["EME"]

# ─────────────────────────────────────────
# OPTIMAL ALLOCATIONS (%)
# ─────────────────────────────────────────

OPTIMAL_ALLOCATIONS = {
    "MSFT":  13.0,
    "GOOGL": 11.0,
    "ASML":  10.0,
    "TSM":    8.0,
    "NVDA":   8.0,
    "AMZN":   7.0,
    "ISRG":   6.0,
    "VRT":    6.0,
    "EME":    5.0,
    "CRWD":   5.0,
    "MRVL":   4.0,
    "BRK-B":  4.0,
    "CVX":    4.0,
    "MPLX":   3.0,
    "GLD":    3.0,
    "SIVR":   0.0,   # EXIT
}

# ─────────────────────────────────────────
# TIER CLASSIFICATION
# ─────────────────────────────────────────

TIERS = {
    "MSFT":  1,
    "GOOGL": 1,
    "ASML":  1,
    "TSM":   1,
    "NVDA":  2,
    "AMZN":  3,
    "ISRG":  3,
    "VRT":   3,
    "EME":   3,
    "CRWD":  3,
    "MRVL":  3,
    "BRK-B": 4,
    "CVX":   4,
    "MPLX":  4,
    "GLD":   4,
    "SIVR":  0,
}

TIER_NAMES = {
    1: "Core — Reasonable Valuation",
    2: "Core — Stretched Valuation",
    3: "Growth + Catalyst",
    4: "Defensive / Hedge",
    0: "EXIT",
}

# ─────────────────────────────────────────
# BUY LIMITS
# ─────────────────────────────────────────

BUY_LIMITS = {
    "NVDA":  159.00,   # Fib38=$177 Fib50=$165 Fib61=$153 AnalystLow=$140
    "GLD":   395.00,   # Fib38=$418 Fib50=$395 Fib61=$371 (ETF, no PE/analyst)
    "EME":   666.00,   # Fib38=$722 Fib50=$666 Fib61=$610 AnalystLow=$848 PE=$519
    "GOOGL": 256.00,   # Fib38=$296 Fib50=$268 Fib61=$241 AnalystLow=$185 PE=$256
    "ASML":  1099.00,  # Fib38=$1199 Fib50=$1099 Fib61=$999 AnalystLow=$907 PE=$1338
    "CRWD":  399.00,   # Fib50=$454 Fib61=$429 AnalystLow=$368 PE=$278
    "AMZN":  222.00,   # Fib38=$236 Fib50=$227 Fib61=$217 AnalystLow=$207
}

SELL_LIMITS = {
    "TSM":   482.00,   # AnalystMean=$463 FibExt27=$469 PE=$482 AnalystHigh=$600
}

# ─────────────────────────────────────────
# SCHEDULE TIMES (24hr, ET)
# ─────────────────────────────────────────

SCHEDULE = {
    "pre_market":   "08:00",
    "market_open":  "09:35",
    "midday":       "12:30",
    "market_close": "16:05",
    "weekly":       "Friday 16:30",
}
