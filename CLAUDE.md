# CLAUDE.md
# KiKo — Kiran Komati's Portfolio Assistant
# Read this entire file before making ANY changes

---

## What Is This Project?

KiKo is a personal Telegram portfolio management bot built for Kiran Komati.

**Goal:** Grow a portfolio to **$1,000,000 by December 31, 2035**
**Target CAGR:** 18.0% (floor: 16.8%, stretch: 20.0%)
**Monthly contributions:** $1,500/month from Jan 2026 through Dec 2030

Full requirements are in `REQUIREMENTS.md` — read it before adding any new features.

---

## How To Run

```bash
# Install dependencies
pip install -r requirements.txt

# Run the bot (foreground)
python main.py

# Run in background (keeps running after terminal closes)
nohup python main.py &

# Recalculate volatility sigmas manually
python update_sigmas.py
```

---

## Project Structure

```
kiko/
├── main.py              ← Bot entry point + APScheduler cron jobs
├── update_sigmas.py     ← Standalone sigma recalculation script (also importable)
├── requirements.txt     ← Python dependencies
├── REQUIREMENTS.md      ← Master requirements (READ FIRST)
├── CLAUDE.md            ← This file
├── .env                 ← Secrets (NEVER touch or read)
├── .gitignore           ← Protects .env
│
├── config/
│   └── settings.py      ← All constants, targets, ticker lists, and sigma values
│
├── bot/
│   ├── commands.py      ← All Telegram /command handlers + HOLDINGS/CASH state
│   ├── routines.py      ← 6 scheduled routines (5 daily + 1 quarterly)
│   ├── compliance.py    ← 30-day trading restriction enforcement
│   ├── prices.py        ← yfinance price fetching + 60s per-ticker cache
│   ├── signals.py       ← Multi-factor buy/sell signal detection
│   ├── calculations.py  ← GBM limits, CAGR, projections, allocations (pure math)
│   ├── github_sync.py   ← Read/write Markdown and JSON files on GitHub
│   └── ai_chat.py       ← Gemini AI free-form chat (context builder, history, safety filters)
│
└── data/                ← Stored in GitHub repo, never edited directly
    ├── 1_holdings.md    ← Current positions (human-readable)
    ├── 2_allocations.md ← Current vs target %
    ├── 3_buy_limits.md  ← GBM-derived buy limit orders
    ├── 4_sell_rules.md  ← Exit criteria per position
    ├── 5_thesis.md      ← Investment thesis for each ticker
    ├── 6_goal_tracker.md← $1M progress log
    ├── 7_watchlist.md   ← Tickers under observation
    ├── 8_trade_log.md   ← Every trade ever logged (Markdown table)
    ├── 9_compliance.md  ← Active and historical 30-day restrictions
    └── json/
        └── holdings.json← Machine-readable holdings (shares, avg_cost, cash)
```

---

## Critical Rules — Never Break These

```
1. NEVER read, edit, or expose .env
   Credentials live there — hands off completely

2. NEVER hardcode credentials
   All secrets come from .env via os.getenv()

3. NEVER add more than 15 stocks
   MAX_POSITIONS = 15 is a hard limit enforced in settings.py

4. NEVER remove compliance checks
   The 30-day rule is enforced in bot/compliance.py
   ETFs (GLD, SIVR) are the only exempt tickers

5. ALWAYS read REQUIREMENTS.md
   before adding any new feature or command

6. NEVER modify data/*.md files directly
   They live on GitHub and are updated only via github_sync.py

7. ALWAYS keep .env in .gitignore
   It must never be committed or pushed to GitHub
```

---

## Module Responsibilities

| Module | Responsibility | Imports |
|--------|---------------|---------|
| `config/settings.py` | All constants and parameters | os, dotenv |
| `bot/calculations.py` | Pure math — GBM limits, CAGR, projections | settings |
| `bot/prices.py` | yfinance fetching, 60s cache, technicals | calculations, settings |
| `bot/compliance.py` | 30-day rule enforcement | settings |
| `bot/signals.py` | Multi-factor buy/sell signal scoring | prices, calculations, settings |
| `bot/github_sync.py` | GitHub API read/write for .md and .json files | settings |
| `bot/ai_chat.py` | Gemini AI chat: context builder, rate limiting, history, safety filters | prices, signals, compliance, calculations, github_sync, settings |
| `bot/commands.py` | All /command handlers; holds HOLDINGS/CASH state | all of the above |
| `bot/routines.py` | Scheduled routines; uses commands state | prices, signals, calculations, compliance, github_sync, commands |
| `update_sigmas.py` | Volatility recalculation; rewrites settings.py | prices, settings |
| `main.py` | Bot startup, handler registration, scheduler wiring | commands, routines, settings |

**Dependency rule:** `calculations.py` has no bot dependencies (pure math).
`prices.py` imports only `calculations` and `settings`.  Nothing in the data
layer imports from `commands.py` except `routines.py` (for HOLDINGS/CASH/TRADE_LOG).
`ai_chat.py` reads all 9 GitHub `.md` files on every chat message for full context.

---

## Price Caching

`bot/prices.py` maintains a **per-ticker 60-second cache** (`_ticker_cache`).

- `get_all_prices(["NVDA", "GOOGL"])` fetches from yfinance and caches both.
- A second call within 60 seconds returns cached values without a network hit.
- Overlapping sets benefit: if `/portfolio` and `/rebalance` fire within 60s, prices
  are fetched only once.
- The cache is process-scoped (module-level dict) and not thread-safe, which is
  fine because the bot runs on a single asyncio event loop.

---

## GBM Limit Model

Buy and sell limits use the Geometric Brownian Motion first-passage-time formula:

```
buy_limit  = current_price × exp(-GBM_Z × σ × √T)
sell_limit = current_price × exp(+GBM_Z × σ × √T)

Where:
  σ (sigma) = annualized historical volatility (from BUY/SELL_LIMIT_SIGMAS)
  T         = GBM_HORIZON = 0.5 years (6 months)
  GBM_Z     = 0.6588  — z-score for 51% first-passage probability
              derived as |Φ⁻¹(1 − 0.51)| ≈ |Φ⁻¹(0.49)|
```

**Interpretation:** There is a 51% probability the stock touches the computed
limit at least once within the next 6 months.

### Updating Sigmas

Sigmas are recalculated from 2 years of daily price history via `update_sigmas.py`.
The update rewrites the `BUY_LIMIT_SIGMAS` block in `config/settings.py` in-place.

| Method | When |
|--------|------|
| `python update_sigmas.py` | Manual (from terminal) |
| `/update_sigmas` in Telegram | On-demand via bot |
| `routine_quarterly()` | Automatically on Jan 1, Apr 1, Jul 1, Oct 1 |

### Current Sigma Values

```
NVDA:  48%  ← High volatility growth stock
CRWD:  48%  ← Cybersecurity volatility
ASML:  44%  ← Semiconductor equipment
EME:   40%  ← Industrial services
AMZN:  32%  ← E-commerce / cloud
GOOGL: 30%  ← Search / ads
GLD:   23%  ← Gold ETF (lowest)
TSM:   35%  ← SELL limit only
```

---

## Scheduled Routines

All times are US Eastern (America/New_York).  APScheduler handles DST automatically.

| ID | Function | Schedule | Content |
|----|----------|----------|---------|
| `pre_market` | `routine_pre_market` | Mon–Fri 08:00 | Portfolio value, compliance locks, limit alerts, buy limits focus list |
| `market_open` | `routine_market_open` | Mon–Fri 09:35 | Positions with \|change\| ≥ 2%, limit alerts |
| `midday` | `routine_midday` | Mon–Fri 12:30 | Signal scan; sends alert only if sell signals or limit alerts exist |
| `end_of_day` | `routine_end_of_day` | Mon–Fri 16:05 | Day P&L, top 3 gainers, bottom 2 laggards, GitHub sync |
| `weekly_review` | `routine_weekly` | Friday 16:30 | Full allocation drift, signal summary, next-week priorities |
| `quarterly_sigma_update` | `routine_quarterly` | Jan/Apr/Jul/Oct 1st 09:00 | Sigma recalibration + change notification |

---

## Signal Detection Logic

`bot/signals.py` scores each holding against independent criteria.
A position needs **2+ triggers** to generate a BUY or SELL signal (reduces noise).

**BUY triggers (+1 each):**
1. RSI ≤ 45 (momentum cooling)
2. Price within 5% of 200-day MA (support zone)
3. Underweight by ≥ 5% (allocation urgency)
4. Bullish trend AND RSI < 60 (trend intact, not overbought)

**SELL triggers (+1 each):**
1. Below 200-day MA (uptrend broken)
2. RSI < 38 (momentum deteriorating)
3. Overweight by ≥ 5% (trim candidate)
4. Bearish trend (both MAs declining)
5. Within 3% of GBM sell limit

**WATCH:** Below 50MA, OR RSI < 45, OR overweight ≥ 3% (no full signal)

---

## Compliance Rule

```
Per ticker — applies to both trade directions:
  BUY  today → cannot SELL for 30 calendar days
  SELL today → cannot BUY  for 30 calendar days

ETF exemption: GLD and SIVR are always exempt (can trade freely)
```

- Enforced in `bot/compliance.py`
- `/trade` calls `check_clearance()` before executing; blocks non-compliant trades
- `/compliance` lists all active locks
- `/clearance TICKER` checks a single ticker
- `get_all_restrictions()` returns only tickers with `days_left > 0`

---

## Holdings State

`HOLDINGS` and `CASH` are module-level variables in `bot/commands.py`.
They are loaded at bot startup from `holdings.json` on GitHub.
If GitHub is unavailable, `_DEFAULT_HOLDINGS` is used as a fallback.

Every `/trade` call:
1. Validates compliance
2. Mutates `HOLDINGS[ticker]["shares"]` and `CASH` in memory
3. Appends to `TRADE_LOG` in memory
4. Writes to `8_trade_log.md` and `9_compliance.md` on GitHub
5. Persists the updated `HOLDINGS` and `CASH` to `holdings.json` on GitHub

---

## Tier System

```
Tier 1 Core (reasonable valuation):   MSFT(13%)  GOOGL(11%)  ASML(10%)  TSM(8%)
Tier 2 Core (stretched valuation):    NVDA(8%)
Tier 3 Growth + Catalyst:             AMZN(7%)  ISRG(6%)  VRT(6%)  EME(5%)  CRWD(5%)  MRVL(4%)
Tier 4 Defensive / Hedge:             BRK-B(4%)  CVX(4%)  MPLX(3%)  GLD(3%)
EXIT:                                  SIVR(0%)  ← being wound down
```

---

## Telegram Commands Reference

| Command | Description |
|---------|-------------|
| `/start` | Welcome message + full command list |
| `/portfolio` | Allocation drift table sorted by gap; shows E/X (entry/exit) prices |
| `/holdings` | Shares, live price, market value, unrealized G/L%; sorted by value |
| `/rebalance` | Actionable plan: what to trim/add today with dollar amounts and buy limits |
| `/trade buy\|sell TICKER SHARES PRICE` | Log a trade; compliance-checked |
| `/compliance` | All active 30-day restriction locks |
| `/clearance TICKER` | Check if a specific ticker is clear to trade |
| `/goal` | $1M progress, CAGR scenarios, year-by-year projections, contribution runway |
| `/cagr` | Actual CAGR since baseline, required CAGR from today, 2035 projections |
| `/limits` | GBM buy/sell limits vs live prices; analyst targets as sanity check |
| `/signals` | Full signal scan: sell/buy/watch signals + limit alerts |
| `/stock TICKER` | Live price, RSI, 50/200-day MAs, trend, tier, buy limit |
| `/thesis TICKER` | Investment thesis from 5_thesis.md |
| `/cash` | Show cash balance |
| `/cash add AMOUNT` | Deposit funds (adds to existing balance) |
| `/cash set AMOUNT` | Correct cash balance to exact amount |
| `Free-form message` | Ask Gemini AI anything (no `/` needed); e.g., "Should I buy more NVDA?" |
| `/update_sigmas` | Recalculate BUY_LIMIT_SIGMAS from 2-year historical data |

---

## V1 Scope — What's Built

```
✅ /portfolio — allocation drift + E/X prices (sorted by gap)
✅ /holdings  — shares, prices, G/L%
✅ /rebalance — actionable buy/trim plan with limits
✅ /trade     — compliance-checked trade logging
✅ /compliance + /clearance — 30-day restriction enforcement
✅ /goal      — $1M progress + tiered CAGR projections
✅ /cagr      — actual vs required CAGR dashboard
✅ /limits    — GBM limits + analyst targets
✅ /signals   — multi-factor signal scan
✅ /stock     — technicals (RSI, MAs, trend)
✅ /thesis    — investment thesis lookup
✅ /cash      — cash balance management (add/set)
✅ /update_sigmas — on-demand volatility recalibration
✅ Free-form chat (Gemini AI) — natural language portfolio analysis
✅ 5 daily + 1 quarterly scheduled routines
✅ GitHub .md and .json file sync
✅ yfinance price fetching with 60-second per-ticker cache
✅ BUY_LIMIT_SIGMAS auto-calculated from historical volatility
✅ GBM-derived buy/sell limits (51% first-passage probability)
```

## V1 Backlog — Do Not Build Yet

```
❌ Chart image generation
❌ Multi-user support
```

---

## How To Test Changes

```bash
# After any code change, restart the bot
python main.py

# Test the key user flows in Telegram:
/portfolio          ← allocation drift table renders correctly
/holdings           ← G/L% correct for your positions
/goal               ← progress % and projections look right
/compliance         ← no false locks
/trade buy NVDA 1 450.00   ← trade logs, compliance updates, cash adjusts

# Test the sigma script independently:
python update_sigmas.py     ← should print volatilities and update settings.py
```

---

## GitHub Repo

```
Owner: kiranchowdarykomati
Repo:  kiko-portfolio-assistant
Branch: main
```

---

## After Any Change

```bash
git add .
git commit -m "describe what changed and why"
git push
python main.py
```
