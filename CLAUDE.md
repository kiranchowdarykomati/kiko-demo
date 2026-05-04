# CLAUDE.md
# KiKo — Kiran Komati's Portfolio Assistant
# Read this before making ANY changes

---

## What Is This Project?

KiKo is a personal Telegram portfolio management bot
built for Kiran Komati to track a $1,000,000 investment
goal by December 31, 2035.

Full requirements are in REQUIREMENTS.md — read it first.

---

## How To Run

```bash
# Install dependencies
pip install -r requirements.txt

# Run the bot
python main.py

# Run in background
nohup python main.py &
```

---

## Project Structure

```
kiko/
├── main.py              ← Bot entry point + scheduler
├── requirements.txt     ← Dependencies
├── REQUIREMENTS.md      ← Master requirements (READ FIRST)
├── CLAUDE.md            ← This file
├── .env                 ← Secrets (NEVER touch or read)
├── .gitignore           ← Protects .env
│
├── config/
│   └── settings.py      ← Constants + reads from .env
│
├── bot/
│   ├── commands.py      ← All Telegram /commands
│   ├── routines.py      ← 6 scheduled routines (5 daily + quarterly)
│   ├── compliance.py    ← 30-day trading rule checker
│   ├── prices.py        ← yfinance price fetching
│   ├── signals.py       ← Buy/sell signal detection
│   ├── calculations.py  ← CAGR, allocations, projections
│   └── github_sync.py   ← Read/write GitHub .md files
│
└── data/
    ├── 1_holdings.md    ← Current positions
    ├── 2_allocations.md ← Current vs target %
    ├── 3_buy_limits.md  ← Limit order targets
    ├── 4_sell_rules.md  ← Exit rules
    ├── 5_thesis.md      ← Why each stock is owned
    ├── 6_goal_tracker.md← $1M progress
    ├── 7_watchlist.md   ← Stocks being tracked
    ├── 8_trade_log.md   ← Every trade recorded
    └── 9_compliance.md  ← 30-day restrictions
```

---

## Critical Rules — Never Break These

```
1. NEVER read, edit, or expose .env
   Credentials live there — hands off

2. NEVER hardcode credentials
   All secrets come from .env via os.getenv()

3. NEVER add more than 15 stocks
   MAX_POSITIONS = 15 is a hard limit

4. NEVER remove compliance checks
   30-day rule is a legal requirement
   ETFs (GLD, SIVR) are exempt

5. ALWAYS read REQUIREMENTS.md
   before adding new features

6. NEVER modify data/*.md files directly
   These are updated by github_sync.py

7. ALWAYS keep .env in .gitignore
   It must never go to GitHub
```

---

## How BUY_LIMIT_SIGMAS Are Calculated

BUY_LIMIT_SIGMAS are **no longer hardcoded** — they are calculated programmatically from historical volatility:

### Calculation Method
```python
# 1. Fetch 2 years of historical daily prices via yfinance
# 2. Calculate daily percentage returns: r_t = (price_t / price_{t-1}) - 1
# 3. Compute standard deviation of daily returns: σ_daily = std(r_t)
# 4. Annualize volatility: σ_annual = σ_daily × √(252 trading days)
```

### Usage in GBM Model
```python
buy_limit = current_price × exp(-GBM_Z × σ_annual × √(horizon_months/12))
# GBM_Z = 0.6588 (51% first-passage probability)
# horizon = 0.5 years (6 months)
```

### Updating Sigmas
- **Manual**: Run `python update_sigmas.py`
- **Via Bot**: Send `/update_sigmas` command
- **Automatic**: Quarterly routine (1st of Jan/Apr/Jul/Oct)
- **Frequency**: Every 3 months or when volatility regimes change significantly

### Current Values (Auto-calculated)
```
NVDA:  48.4%  ← High volatility growth stock
CRWD:  47.7%  ← Cybersecurity volatility
ASML:  44.0%  ← Semiconductor volatility
EME:   40.5%  ← Industrial volatility
GOOGL: 30.1%  ← Tech moderate volatility
AMZN:  32.1%  ← E-commerce volatility
GLD:   22.7%  ← Gold ETF low volatility
```

```python
GOAL_AMOUNT = 1_000_000        # $1M target
GOAL_DATE = "2035-12-31"       # Deadline
CAGR_FLOOR   = 16.8            # Minimum  — reaches $1M by 2035
CAGR_TARGET  = 18.0            # Primary  — used in all calculations
CAGR_STRETCH = 20.0            # Stretch goal
REQUIRED_CAGR = CAGR_TARGET    # Alias used across codebase
MONTHLY_CONTRIBUTION = 1500    # Monthly investment
MAX_POSITIONS = 15             # Hard stock limit
REBALANCE_TRIGGER_PCT = 5.0    # Drift threshold
COMPLIANCE_DAYS = 30           # Trading restriction days
ETF_TICKERS = ["GLD", "SIVR"] # Exempt from compliance
```

---

## Current Holdings (15 stocks)

```
MSFT, TSM, VRT, ASML, MRVL,
GOOGL, MPLX, ISRG, AMZN, CVX,
BRK-B, NVDA, CRWD, SIVR, EME
```

---

## Telegram Commands

```
/portfolio       → Allocation gaps + E/X prices
/holdings        → Shares, prices, values, G/L%
/allocation      → Current vs target %
/rebalance       → What to buy/trim
/trade           → Log a trade
/compliance      → Active restrictions
/clearance       → Check one ticker
/goal            → $1M progress
/limits          → Buy/sell limit orders
/stock           → Price + technicals
/thesis          → Investment thesis
/cash            → Cash position (add/set to deposit or correct balance)
/update_sigmas   → Recalculate BUY_LIMIT_SIGMAS from historical volatility
```

---

## V1 Scope — What's Built

```
✅ /portfolio — allocation + E/X drift view
✅ /holdings — shares, prices, G/L%
✅ /trade with compliance check
✅ /compliance and /clearance
✅ /goal with CAGR tracking
✅ 5 daily + 1 quarterly scheduled routines
✅ Quarterly sigma update routine
✅ GitHub .md file sync
✅ yfinance price fetching
✅ Buy/sell signal detection
✅ BUY_LIMIT_SIGMAS calculated from historical volatility
```

## V1 Backlog — Do Not Build Yet

```
❌ Gemini AI integration (research.py)
❌ Free-form chat handler
❌ Chart images
❌ /signals command
❌ holdings.json persistent state
❌ Multi-user support
```

---

## Compliance Rule

```
Per ticker, both directions:
BUY today → cannot SELL for 30 days
SELL today → cannot BUY for 30 days

ETFs exempt: GLD, SIVR
Other tickers: completely unaffected
```

---

## Tier System

```
Tier 1 Core:     MSFT(13%) GOOGL(11%) ASML(10%) TSM(8%)
Tier 2 Core:     NVDA(8%)
Tier 3 Growth:   AMZN(7%) ISRG(6%) VRT(6%) EME(5%) CRWD(5%) MRVL(4%)
Tier 4 Hedge:    BRK-B(4%) CVX(4%) MPLX(3%) GLD(3%)
EXIT:            SIVR(0%)
```

---

## How To Test Changes

```bash
# Restart bot after any change
python main.py

# Test in Telegram:
/portfolio
/holdings
/goal
/compliance
/trade buy NVDA 1 208.50
```

---

## GitHub Repo

```
kiranchowdarykomati/kiko-portfolio-assistant
Branch: main
```

---

## After Any Change

```bash
git add .
git commit -m "describe what you changed"
git push
python main.py
```
