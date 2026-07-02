"""
config/settings.py — KiKo Runtime Configuration
=================================================
All constants, targets, ticker lists, and allocation weights live here.
Secrets (Telegram token, GitHub credentials) are loaded from .env via python-dotenv
and are NEVER hardcoded.

Design rule: every number that drives bot behavior is a named constant in this file
so that changing a target or limit requires editing exactly one place.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────────────────────────────────────
# SECRETS — loaded from .env; never hardcode these values
# ─────────────────────────────────────────────────────────────────────────────

TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

GITHUB_TOKEN  = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO   = os.getenv("GITHUB_REPO", "")   # format: "username/repo"
GITHUB_BRANCH = "main"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")  # free-form chat + /news
XAI_API_KEY    = os.getenv("XAI_API_KEY", "")     # /sentiment only (Grok x_search)

# ─────────────────────────────────────────────────────────────────────────────
# INVESTMENT GOAL — $1,000,000 by December 31, 2035
#
# Three CAGR scenarios let the bot show a range instead of a single projection:
#   Floor   = minimum rate needed — still hits $1M by the deadline
#   Target  = primary working assumption — used in all "expected" calculations
#   Stretch = aspirational — shows upside if portfolio outperforms
#
# REQUIRED_CAGR is an alias for CAGR_TARGET so both names work across the code.
# ─────────────────────────────────────────────────────────────────────────────

GOAL_AMOUNT   = 1_000_000      # hard target in USD
GOAL_DATE     = "2035-12-31"   # deadline ISO string
CAGR_FLOOR    = 16.8           # minimum annualized return — reaches ~$1.01M in 2035
CAGR_TARGET   = 18.0           # primary target — reaches ~$1.12M in 2035
CAGR_STRETCH  = 20.0           # stretch goal  — reaches ~$1.34M in 2035
REQUIRED_CAGR = CAGR_TARGET    # alias used across calculations module

# ─────────────────────────────────────────────────────────────────────────────
# CONTRIBUTION SCHEDULE
#
# $1,500/month is deposited from Jan 2026 through Dec 2030 (60 months total).
# After 2030 the portfolio is expected to grow on its own to cross $1M.
# BASELINE_VALUE is the starting portfolio value used for CAGR tracking.
# ─────────────────────────────────────────────────────────────────────────────

MONTHLY_CONTRIBUTION = 1500           # USD per month
CONTRIBUTION_START   = "2026-01-01"   # first contribution date
CONTRIBUTION_END     = "2030-12-31"   # final contribution date (inclusive)
BASELINE_VALUE       = 125000         # portfolio value at CONTRIBUTION_START for CAGR math

# ─────────────────────────────────────────────────────────────────────────────
# POSITION LIMITS
#
# MAX_POSITIONS is a hard cap — the bot will never recommend adding a 16th stock.
# REBALANCE_TRIGGER_PCT is the drift threshold: if a position is >5% above or
# below its target allocation, it shows as a red "ADD!" or "TRIM!" in /portfolio.
# ─────────────────────────────────────────────────────────────────────────────

MAX_POSITIONS        = 15    # absolute maximum number of distinct stocks
MAX_POSITION_PCT     = 20.0  # no single position should exceed this % of portfolio
MIN_POSITION_PCT     = 1.0   # minimum viable position size
REBALANCE_TRIGGER_PCT = 5.0  # drift beyond this % triggers a red "TRIM/ADD" action

# ─────────────────────────────────────────────────────────────────────────────
# COMPLIANCE — 30-day wash-sale-style rule
#
# After any BUY, the same ticker cannot be SOLD for 30 days (and vice versa).
# This is a personal discipline rule, not a legal requirement, but compliance.py
# enforces it strictly. ETFs (GLD, SIVR) are permanently exempt.
# ─────────────────────────────────────────────────────────────────────────────

COMPLIANCE_DAYS = 30                  # lockout window in calendar days
ETF_TICKERS     = ["GLD", "SIVR"]     # always exempt from compliance locks

# ─────────────────────────────────────────────────────────────────────────────
# TICKERS
# ─────────────────────────────────────────────────────────────────────────────

OWNED_TICKERS = [
    "MSFT", "TSM", "VRT", "ASML", "MRVL",
    "GOOGL", "MPLX", "ISRG", "AMZN", "CVX",
    "BRK-B", "NVDA", "CRWD", "SIVR", "EME"
]

WATCHLIST_TICKERS = ["EME"]  # candidates being observed but not yet at target allocation

# ─────────────────────────────────────────────────────────────────────────────
# OPTIMAL ALLOCATIONS (%)
#
# These are the long-term target weights for each position.  The percentages
# must not necessarily sum to exactly 100 — cash fills the gap.
#
# Tier structure:
#   Tier 1 Core (reasonable valuation): MSFT 13%, GOOGL 11%, ASML 10%, TSM 8%
#   Tier 2 Core (stretched valuation):  NVDA 8%
#   Tier 3 Growth:  AMZN 7%, ISRG 6%, VRT 6%, EME 5%, CRWD 5%, MRVL 4%
#   Tier 4 Hedge:   BRK-B 4%, CVX 4%, MPLX 3%, GLD 3%
#   EXIT:           SIVR 0%  ← being wound down
# ─────────────────────────────────────────────────────────────────────────────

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
    "SIVR":   0.0,  # EXIT — target is 0%; trim on any rally
}

# ─────────────────────────────────────────────────────────────────────────────
# TIER CLASSIFICATION
#
# Used by /stock to show which strategic bucket a position belongs to.
# Tier number → tier name mapping is in TIER_NAMES below.
# ─────────────────────────────────────────────────────────────────────────────

TIERS = {
    "MSFT":  1, "GOOGL": 1, "ASML":  1, "TSM":   1,
    "NVDA":  2,
    "AMZN":  3, "ISRG":  3, "VRT":   3, "EME":   3, "CRWD":  3, "MRVL":  3,
    "BRK-B": 4, "CVX":   4, "MPLX":  4, "GLD":   4,
    "SIVR":  0,
}

TIER_NAMES = {
    1: "Core — Reasonable Valuation",
    2: "Core — Stretched Valuation",
    3: "Growth + Catalyst",
    4: "Defensive / Hedge",
    0: "EXIT",
}

# ─────────────────────────────────────────────────────────────────────────────
# GBM LIMIT PARAMETERS
#
# Buy and sell limits are derived from the Geometric Brownian Motion (GBM)
# first-passage-time model.  The formula is:
#
#   buy_limit  = current_price × exp(-GBM_Z × σ × √T)
#   sell_limit = current_price × exp(+GBM_Z × σ × √T)
#
# where:
#   σ (sigma)  = annualized historical volatility of the stock (from BUY/SELL_LIMIT_SIGMAS)
#   T          = GBM_HORIZON in years (0.5 = 6 months)
#   GBM_Z      = z-score corresponding to a 51% first-passage probability
#                Φ⁻¹(1 − 0.51) ≈ 0.6588 (derived analytically)
#
# Interpretation: there is a 51% chance the stock touches the computed limit
# at least once within the next 6 months.  Limits update automatically each
# time prices are fetched (no manual override needed).
#
# BUY_LIMIT_SIGMAS — sigmas for stocks where we WANT to accumulate on dips.
# SELL_LIMIT_SIGMAS — sigmas for stocks where we may TRIM into strength.
#
# Run `python update_sigmas.py` or send /update_sigmas to recalculate from
# 2 years of historical data.  Frequency: every quarter or after vol-regime shifts.
# ─────────────────────────────────────────────────────────────────────────────

GBM_HORIZON = 0.5     # time horizon in years (6 months)
GBM_Z       = 0.6588  # |Φ⁻¹(0.255)| — z-score for 51% first-passage probability

BUY_LIMIT_SIGMAS = {
    "AMZN":  0.32,
    "ASML":  0.44,
    "CRWD":  0.48,
    "EME":   0.40,
    "GLD":   0.23,
    "GOOGL": 0.30,
    "NVDA":  0.48,
}

SELL_LIMIT_SIGMAS = {
    "TSM":   0.35,
}

# ─────────────────────────────────────────────────────────────────────────────
# SCHEDULE TIMES (24-hour clock, US Eastern Time)
#
# These are reference strings only — the actual scheduler is wired in main.py
# using APScheduler cron jobs.  Times shown here are for documentation.
# ─────────────────────────────────────────────────────────────────────────────

SCHEDULE = {
    "pre_market":   "08:00",           # Mon–Fri: morning brief before open
    "market_open":  "09:35",           # Mon–Fri: 5 min after open, notable movers
    "midday":       "12:30",           # Mon–Fri: midday signal scan
    "market_close": "16:05",           # Mon–Fri: EOD summary + GitHub sync
    "weekly":       "Friday 16:30",    # Weekly review after Friday close
    "quarterly":    "1st Monday 09:00" # 1st of Jan/Apr/Jul/Oct — sigma recalculation
}

# ─────────────────────────────────────────────────────
# FREE-FORM CHAT CONFIGURATION
#
# Gemini API for natural-language portfolio analysis and insights.
# Recommendations only — user must /trade manually to execute.
# ─────────────────────────────────────────────────────

MAX_CHAT_HISTORY         = 20   # Keep last N conversation turns in memory
CHAT_HISTORY_TRIM_SIZE   = 15   # Trim to this size if history exceeds MAX
CHAT_RATE_LIMIT_SECONDS  = 5    # Minimum seconds between chat messages (spam prevention)
CHAT_RESPONSE_TIMEOUT    = 30   # Gemini API call timeout in seconds

# /news and /sentiment — Google Search grounding (costlier than free-form chat)
NEWS_RATE_LIMIT_SECONDS       = 120  # Minimum seconds between /news calls
NEWS_RESPONSE_TIMEOUT         = 90   # Gemini + search grounding timeout in seconds
SENTIMENT_RATE_LIMIT_SECONDS  = 120  # Minimum seconds between /sentiment calls
GROK_SENTIMENT_MODEL          = "grok-4.3"  # native X search tool
