# SYNC.md — KiKo Project State Snapshot
# Generated: 2026-05-02 (updated after eccfdc3)
# Purpose: AI context sync — complete current project state

---

## 1. CURRENT FILE LIST

```
Root
├── main.py              Entry point: registers all commands + starts APScheduler
├── requirements.txt     Python dependencies
├── REQUIREMENTS.md      Master feature requirements (read before adding features)
├── CLAUDE.md            AI instructions and project rules
├── DOCUMENTATION.md     Full technical documentation with Mermaid diagrams
├── SETUP.md             Setup / deployment notes
├── README.md            Project overview
├── SYNC.md              This file — AI sync snapshot
├── .env                 Secrets (NEVER read/edit — TELEGRAM_TOKEN, GITHUB_TOKEN, etc.)
├── .gitignore           Excludes .env from git

config/
└── settings.py          All constants, ticker lists, allocations, schedules

bot/
├── commands.py          All 13 Telegram /command handlers
├── routines.py          5 daily APScheduler routines (pre-market → weekly)
├── compliance.py        30-day trading restriction logic
├── prices.py            yfinance price fetching + technicals + limit alerts
├── signals.py           Buy/sell signal detection across all positions
├── calculations.py      CAGR, goal projections, allocation math
└── github_sync.py       GitHub API: read/write .md files + JSON state

data/
├── 1_holdings.md        Current positions (on GitHub, synced via github_sync.py)
├── 2_allocations.md     Current vs target % (on GitHub)
├── 3_buy_limits.md      Limit order targets (on GitHub)
├── 4_sell_rules.md      Exit rules (on GitHub)
├── 5_thesis.md          Investment thesis per ticker (on GitHub)
├── 7_watchlist.md       Stocks being monitored (on GitHub)
├── 8_trade_log.md       Every trade recorded (on GitHub)
├── 9_compliance.md      Active 30-day restrictions (on GitHub)
└── json/
    └── holdings.json    Persistent portfolio state: shares + avg_cost + cash (on GitHub)

NOTE: data/6_goal_tracker.md is referenced in code but not present locally.
It lives on GitHub and is read via github_sync.py.
```

---

## 2. CURRENT COMMANDS

Registered in `main.py` via `CommandHandler`:

| Telegram Command | Handler Function   | File             |
|------------------|--------------------|------------------|
| /start           | cmd_start          | bot/commands.py  |
| /portfolio       | cmd_portfolio      | bot/commands.py  |
| /holdings        | cmd_holdings       | bot/commands.py  |
| /allocation      | cmd_allocation     | bot/commands.py  |
| /rebalance       | cmd_rebalance      | bot/commands.py  |
| /trade           | cmd_trade          | bot/commands.py  |
| /compliance      | cmd_compliance     | bot/commands.py  |
| /clearance       | cmd_clearance      | bot/commands.py  |
| /goal            | cmd_goal           | bot/commands.py  |
| /limits          | cmd_limits         | bot/commands.py  |
| /stock           | cmd_stock          | bot/commands.py  |
| /thesis          | cmd_thesis         | bot/commands.py  |
| /cash            | cmd_cash           | bot/commands.py  |

Scheduled Routines (APScheduler, America/New_York timezone):

| Routine              | Function              | Schedule               |
|----------------------|-----------------------|------------------------|
| Pre-Market Brief     | routine_pre_market    | Mon-Fri 08:00 ET       |
| Market Open Check    | routine_market_open   | Mon-Fri 09:35 ET       |
| Midday Signal Scan   | routine_midday        | Mon-Fri 12:30 ET       |
| End of Day Summary   | routine_end_of_day    | Mon-Fri 16:05 ET       |
| Weekly Review        | routine_weekly        | Friday 16:30 ET        |

---

## 3. CURRENT SETTINGS

From `config/settings.py`:

```python
# Secrets (from .env)
TELEGRAM_TOKEN          = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID        = os.getenv("TELEGRAM_CHAT_ID")
GITHUB_TOKEN            = os.getenv("GITHUB_TOKEN")
GITHUB_REPO             = os.getenv("GITHUB_REPO")   # "kiranchowdarykomati/kiko-portfolio-assistant"
GITHUB_BRANCH           = "main"
GEMINI_API_KEY          = os.getenv("GEMINI_API_KEY")  # Not used yet (V2 backlog)

# Portfolio constants
GOAL_AMOUNT             = 1_000_000       # $1M target
GOAL_DATE               = "2035-12-31"
CAGR_FLOOR    = 16.8   # Minimum  — $1,008,040
CAGR_TARGET   = 18.0   # Primary  — $1,121,288
CAGR_STRETCH  = 20.0   # Stretch  — $1,339,246
REQUIRED_CAGR = CAGR_TARGET  # Used in calculations
MONTHLY_CONTRIBUTION    = 1500            # $1,500/month
CONTRIBUTION_START      = "2026-01-01"
CONTRIBUTION_END        = "2030-12-31"
MAX_POSITIONS           = 15
MAX_POSITION_PCT        = 20.0
MIN_POSITION_PCT        = 1.0
REBALANCE_TRIGGER_PCT   = 5.0             # Drift % that triggers rebalance action
COMPLIANCE_DAYS         = 30
BASELINE_VALUE          = 147862          # Portfolio value at contribution start

# Tickers
OWNED_TICKERS = [
    "MSFT", "TSM", "VRT", "ASML", "MRVL",
    "GOOGL", "MPLX", "ISRG", "AMZN", "CVX",
    "BRK-B", "NVDA", "CRWD", "SIVR", "EME"
]
ETF_TICKERS        = ["GLD", "SIVR"]      # Exempt from 30-day compliance rule
WATCHLIST_TICKERS  = ["EME"]

# Optimal allocations (%)
OPTIMAL_ALLOCATIONS = {
    "MSFT": 13.0, "GOOGL": 11.0, "ASML": 10.0, "TSM": 8.0,
    "NVDA": 8.0,  "AMZN": 7.0,   "ISRG": 6.0,  "VRT": 6.0,
    "EME": 5.0,   "CRWD": 5.0,   "MRVL": 4.0,  "BRK-B": 4.0,
    "CVX": 4.0,   "MPLX": 3.0,   "GLD": 3.0,   "SIVR": 0.0,
}

# Buy limits
BUY_LIMITS = {
    "NVDA": 200.00, "GLD": 422.00, "EME": 695.00, "GOOGL": 310.00,
    "ASML": 1350.00, "CRWD": 385.00, "AMZN": 228.00,
}

# Sell limits
SELL_LIMITS = {
    "TSM": 388.00,
}

# Schedule times (24hr ET)
SCHEDULE = {
    "pre_market": "08:00", "market_open": "09:35",
    "midday": "12:30", "market_close": "16:05", "weekly": "Friday 16:30",
}
```

---

## 4. CURRENT HOLDINGS

From `data/json/holdings.json` (last_updated: 2026-05-02):

```json
Cash: $17,269.00

Positions:
  MSFT:  51.083 shares  (avg_cost: 257.58)
  TSM:   50.075 shares  (avg_cost: 358.23)
  VRT:   42.010 shares  (avg_cost: 236.35)
  ASML:   7.034 shares  (avg_cost: 750.31)
  MRVL:  57.021 shares  (avg_cost:  76.52)
  GOOGL: 24.251 shares  (avg_cost: 206.80)
  MPLX: 147.955 shares  (avg_cost:  39.78)
  ISRG:  17.000 shares  (avg_cost: 486.70)
  AMZN:  30.000 shares  (avg_cost: 206.50)
  CVX:   32.303 shares  (avg_cost: 162.60)
  BRK-B: 12.000 shares  (avg_cost: 492.00)
  NVDA:  27.609 shares  (avg_cost: 181.13)
  CRWD:  10.000 shares  (avg_cost: 194.90)
  SIVR:  15.000 shares  (avg_cost:  77.20)
  EME:    0.000 shares  (avg_cost:   0.00)  ← Not yet purchased
  GLD:    0.000 shares  (avg_cost:   0.00)  ← Not yet purchased
```

Holdings state flow:
- On startup: `commands.py` calls `read_json("holdings")` from GitHub
- Falls back to `_DEFAULT_HOLDINGS` if GitHub unavailable
- Updated on each `/trade` via `write_json("holdings", ...)`
- CASH is stored alongside positions in holdings.json

---

## 5. RECENT CHANGES

Uncommitted (working directory):
```
bot/github_sync.py  — added load_trade_log(): reads+parses 8_trade_log.md into TRADE_LOG dicts
bot/commands.py     — replaced TRADE_LOG = [] with load_trade_log() call at module init
```

Committed:
```
eccfdc3  add set_my_commands() for Telegram menu autocomplete
9918b00  update README.md CAGR from 14.9% to tiered system
e553e33  update CLAUDE.md and SYNC.md
fe84187  register /holdings, clean up hide mode references
38bd1b2  tiered CAGR floor 16.8 target 18 stretch 20
```

---

## 6. WHAT IS WORKING

These features are fully implemented and functional:

- `/start` — welcome message with command list
- `/portfolio` — live prices via yfinance, allocation table with drift indicators + E/X entry/exit prices
- `/holdings` — shares, live prices, values, G/L% vs Robinhood avg cost, winners/losers summary
- `/allocation` — current vs target % sorted by drift magnitude
- `/rebalance` — buy/sell plan with compliance locks flagged
- `/trade buy|sell TICKER SHARES PRICE` — logs trade, updates HOLDINGS, CASH, GitHub
- `/compliance` — lists all active 30-day restrictions
- `/clearance TICKER` — checks single ticker compliance
- `/goal` — $1M progress, tiered CAGR projections (floor/target/stretch) to 2035, on-track status
- `/limits` — buy/sell limit order table with distance-to-trigger
- `/stock TICKER` — live price + RSI + 50MA/200MA + trend
- `/thesis TICKER` — reads from 5_thesis.md on GitHub
- `/cash` — current cash balance
- Telegram autocomplete menu — `set_my_commands()` via `post_init` in `main.py`
- TRADE_LOG persistence — `load_trade_log()` in `github_sync.py` parses `8_trade_log.md` at startup so compliance checks survive restarts
- Compliance engine — 30-day bidirectional rule, ETF exemption
- Signal detection — RSI + MA + allocation drift triggers
- 5 scheduled daily routines via APScheduler
- GitHub sync — read/write .md files + holdings.json via PyGithub
- yfinance price fetching — single + bulk + technicals + day change

---

## 7. WHAT IS BROKEN OR INCOMPLETE

| Issue | Severity | Details |
|-------|----------|---------|
| `/signals` command missing | Low | `signals.py` exists and is used by routines, but no `/signals` command registered in `main.py`. `/start` lists it in the menu. |
| `/cagr` command missing | Low | `/start` menu lists `/cagr` but no handler exists |
| ~~TRADE_LOG starts empty~~ | ~~Medium~~ | Fixed: `load_trade_log()` in `github_sync.py` parses `8_trade_log.md` on startup; called at module init in `commands.py`. |
| `data/6_goal_tracker.md` not local | Minor | File exists on GitHub but not in local repo clone |
| `GLD` in OPTIMAL_ALLOCATIONS but not in OWNED_TICKERS | Minor | GLD has 3% target but 0 shares — creates persistent allocation gap in `/allocation` |
| `WATCHLIST_TICKERS = ["EME"]` while EME is also owned | Minor | EME is in OWNED_TICKERS (0 shares) and WATCHLIST simultaneously |
| EOD routine does no-op GitHub write | Minor | `routine_end_of_day` reads and rewrites holdings.md with same content as placeholder |

---

## 8. PACKAGES INSTALLED

Relevant packages for this project (from `pip freeze`):

```
python-telegram-bot==20.7
APScheduler==3.10.4
yfinance==1.3.0
PyGithub==2.1.1
python-dotenv==1.0.0
requests==2.31.0
pandas==2.3.3
numpy==2.2.6

# Also available (not currently used by KiKo but installed):
google-generativeai==0.3.2   ← For future Gemini AI integration (V2 backlog)
google-genai==1.65.0
langchain-google-genai==4.2.1
langgraph==1.0.10
openai==1.14.0
Flask==2.3.3
fastapi==0.104.1
```

Full `pip freeze` output (selected):
```
aiohttp==3.13.3
APScheduler==3.10.4
certifi==2026.1.4
pandas==2.3.3
numpy==2.2.6
python-dotenv==1.0.0
python-telegram-bot==20.7
PyGithub==2.1.1
pytz==2025.2
requests==2.31.0
yfinance==1.3.0
```

---

## QUICK REFERENCE FOR NEXT AI

**Entry point:** `main.py` → imports from `bot/commands.py` + `bot/routines.py`

**State lives in:** `bot/commands.py` module-level globals (`HOLDINGS`, `CASH`, `TRADE_LOG`)

**Data persistence:** GitHub via `bot/github_sync.py` (PyGithub → `data/` folder in repo)

**Prices:** `bot/prices.py` → `yfinance` (no API key needed)

**Critical rule:** Never exceed 15 positions (`MAX_POSITIONS = 15`), never bypass 30-day compliance

**Test the bot:** `/portfolio`, `/holdings`, `/goal`, `/compliance`, `/trade buy NVDA 1 208.50`

**Restart after changes:** `python main.py`
