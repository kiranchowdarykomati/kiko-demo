# config/settings.py
# KiKo Configuration

# ─────────────────────────────────────────
# FILL THESE IN BEFORE RUNNING
# ─────────────────────────────────────────

TELEGRAM_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"   # from @BotFather
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID"             # your personal chat ID

GITHUB_TOKEN = "YOUR_GITHUB_PAT"             # GitHub personal access token
GITHUB_REPO = "YOUR_USERNAME/kiko"  # e.g. "johndoe/kiko"
GITHUB_BRANCH = "main"

# ─────────────────────────────────────────
# PORTFOLIO CONSTANTS — DO NOT CHANGE
# ─────────────────────────────────────────

GOAL_AMOUNT = 1_000_000
GOAL_DATE = "2035-12-31"
REQUIRED_CAGR = 14.9
MONTHLY_CONTRIBUTION = 1500
CONTRIBUTION_START = "2026-01-01"
CONTRIBUTION_END = "2030-12-31"
MAX_POSITIONS = 15
MAX_POSITION_PCT = 20.0
MIN_POSITION_PCT = 1.0
REBALANCE_TRIGGER_PCT = 5.0
COMPLIANCE_DAYS = 30
BASELINE_VALUE = 147862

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
    "NVDA":  200.00,
    "GLD":   422.00,
    "EME":   695.00,
    "GOOGL": 310.00,
    "ASML":  1350.00,
    "CRWD":  385.00,
    "AMZN":  228.00,
}

SELL_LIMITS = {
    "TSM":   388.00,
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
