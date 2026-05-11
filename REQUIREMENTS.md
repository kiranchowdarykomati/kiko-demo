# REQUIREMENTS.md
# Master Requirements Document
# KiKo — $1M by 2035
# Last Updated: April 26, 2026

---

## ⚠️ HOW TO USE THIS DOCUMENT

```
READ THIS BEFORE EVERY BUILD SESSION
READ THIS BEFORE MAKING ANY CHANGES
READ THIS WHEN YOU FEEL LOST

This is the single source of truth.
If something conflicts with this document,
this document wins.
```

---

## 1. VISION

### What Am I Building?
```
A personal portfolio management bot
that lives in Telegram and helps me
make disciplined, rules-based investment
decisions toward a $1,000,000 goal
by December 31, 2035.
```

### Why Am I Building It?
```
Problems with previous approach (Gemini):
❌ No persistent memory between sessions
❌ Crashed after a few chats
❌ No portfolio rebalancing system
❌ No compliance tracking
❌ No goal tracking

What this bot solves:
✅ Persistent memory via GitHub .md files
✅ Always available via Telegram
✅ Rules-based rebalancing
✅ Automatic compliance checking
✅ $1M goal tracking with CAGR
```

### What Worked Before That I Want To Keep
```
✅ AI-driven stock picks (Jensen Huang AI layer cake)
✅ Gemini's ability to identify good stocks
✅ Research and thesis building
✅ The AI infrastructure investment theme
```

---

## 2. GOAL PARAMETERS

```
Target:                $1,000,000
Deadline:              December 31, 2035
Current Value:         $147,862 (April 2026)
Time Horizon:          9.67 years
Required CAGR:         16.8%
Monthly Contribution:  $1,500
Contribution Start:    January 2026
Contribution End:      December 2030
Total Contributions:   $90,000 planned
Contributed So Far:    $6,000 (Jan-Apr 2026)
Remaining:             $84,000 (56 months)
Platform:              Robinhood
Reassessment Date:     January 2031
```

---

## 3. INVESTOR PROFILE

```
Style:           Semi-active (monthly/quarterly reviews)
Risk tolerance:  Growth-oriented but balanced
Employer:        Finance company
                 (compliance restrictions apply)
Goal:            Long-term wealth building
Philosophy:      Buffett — hold winners, cut broken theses
Framework:       Jensen Huang's AI 5-Layer Cake
```

---

## 4. FUNCTIONAL REQUIREMENTS

### 4.1 Portfolio Tracking
```
✅ REQ-001: Show current holdings with live prices
✅ REQ-002: Show current % vs target % per stock
✅ REQ-003: Flag positions that drift >5% from target
✅ REQ-004: Track cash position separately
✅ REQ-005: Show total portfolio value at all times
✅ REQ-006: Segregate stocks into OWNED and WATCHLIST
```

### 4.2 Trade Entry
```
✅ REQ-007: Enter trades via Telegram command
           Format: /trade buy TICKER SHARES PRICE
           Format: /trade sell TICKER SHARES PRICE
✅ REQ-008: Auto-update all .md files after trade
✅ REQ-009: Auto-push changes to GitHub after trade
✅ REQ-010: Log every trade in 8_trade_log.md
✅ REQ-011: Show portfolio impact after each trade
```

### 4.3 Compliance
```
✅ REQ-012: 30-day restriction per ticker both directions
           BUY → cannot SELL same ticker for 30 days
           SELL → cannot BUY same ticker for 30 days
✅ REQ-013: Restriction is PER TICKER ONLY
           Other tickers completely unaffected
✅ REQ-014: ETFs exempt from compliance rules
           GLD and SIVR can be traded anytime
✅ REQ-015: Bot blocks restricted trades automatically
✅ REQ-016: Show unlock dates for all restrictions
✅ REQ-017: Check compliance before every trade suggestion
```

### 4.4 Rebalancing
```
✅ REQ-018: Show allocation drift monthly
✅ REQ-019: Trigger rebalancing at 5% drift
✅ REQ-020: Check compliance before suggesting trades
✅ REQ-021: Prioritize sells before buys
✅ REQ-022: Show dollar amount needed per position
✅ REQ-023: Always frame rebalancing toward $1M goal
```

### 4.5 Buy/Sell Signals
```
✅ REQ-024: Daily signal scan across all holdings
✅ REQ-025: Buy signal = trigger 3 of 5 technical criteria
✅ REQ-026: Sell signal = trigger 2 of 5 criteria
✅ REQ-027: Alert when price within 3% of limit order
✅ REQ-028: RSI, 50MA, 200MA used in signals
✅ REQ-029: MACD used in signals
✅ REQ-030: Signals must consider 6-month time horizon
```

### 4.6 Goal Tracking
```
✅ REQ-031: Show progress toward $1M at any time
✅ REQ-032: Track actual CAGR vs required 16.8%
✅ REQ-033: Show year-by-year projection table
✅ REQ-034: Flag if CAGR falls below 13% for 2 quarters
✅ REQ-035: Track monthly contributions
✅ REQ-036: Snapshot portfolio value monthly
```

### 4.7 Scheduled Routines
```
✅ REQ-037: 5 daily + 1 quarterly automated routines:
           Routine 1: Pre-market briefing — 8:00 AM (Mon-Fri)
           Routine 2: Market open check — 9:35 AM (Mon-Fri)
           Routine 3: Midday scan — 12:30 PM (Mon-Fri)
           Routine 4: End of day summary — 4:05 PM (Mon-Fri)
           Routine 5: Weekly review — Friday 4:30 PM
           Routine 6: Quarterly sigma update — 1st of quarter 9:00 AM
```

### 4.8 Free-Form Chat (KEY REQUIREMENT)
```
✅ REQ-038: User can ask ANYTHING in natural language
           "How is my portfolio doing today?"
           "Should I rebalance this week?"
           "Is NVDA still worth holding?"
           "Market is crashing, should I panic?"

✅ REQ-039: Bot must answer with FULL portfolio context
           Current holdings + values
           Allocation gaps
           Compliance restrictions
           $1M goal progress
           Investment thesis per stock
           Buy/sell rules

✅ REQ-040: Answers must be concise for Telegram
           (mobile screen friendly)

✅ REQ-041: Answers must always reference $1M goal
```

### 4.9 Research
```
✅ REQ-042: Deep dive on any ticker via /stock command
✅ REQ-043: Show investment thesis per stock
✅ REQ-044: Gemini provides AI analysis layer
✅ REQ-045: yfinance provides live price data
✅ REQ-046: Technical analysis included in research
           (RSI, MA, MACD, support/resistance)
✅ REQ-047: Limit order targets based on technicals
✅ REQ-048: Limits sized for 51% fill probability
✅ REQ-049: Time horizon applied to all limit targets
           (currently 6-month horizon)
```

### 4.10 Watchlist
```
✅ REQ-050: Track stocks not yet owned
✅ REQ-051: Maximum 8 tickers on watchlist
✅ REQ-052: Every watchlist stock needs buy trigger
✅ REQ-053: Every watchlist stock needs thesis
✅ REQ-054: Must fit AI layer cake OR hedge role
```

---

## 5. NON-FUNCTIONAL REQUIREMENTS

### 5.1 Availability
```
✅ REQ-055: Bot must run 24/7
✅ REQ-056: Hosted on always-on server
           (Railway free tier or Hostinger VPS)
✅ REQ-057: Must survive server restarts
           (state stored in GitHub, not memory)
```

### 5.2 Performance
```
✅ REQ-058: Respond to commands within 5 seconds
✅ REQ-059: Price fetches must complete within 10 seconds
✅ REQ-060: Scheduled routines must fire on time
```

### 5.3 Reliability
```
✅ REQ-061: GitHub is the single source of truth
✅ REQ-062: Every trade must be logged before confirming
✅ REQ-063: Never lose trade history
✅ REQ-064: All .md files updated after every trade
✅ REQ-065: Push to GitHub after every update
```

### 5.4 Security
```
✅ REQ-066: All credentials in .env file
✅ REQ-067: .env never committed to GitHub
✅ REQ-068: GitHub repo set to PRIVATE
✅ REQ-069: Bot only responds to your chat ID
```

### 5.5 Mobile-First
```
✅ REQ-070: All messages readable on phone screen
✅ REQ-071: Keep responses concise
           (6-8 lines max for routine messages)
✅ REQ-072: Use emojis for quick visual scanning
✅ REQ-073: Tables formatted for mobile width
```

---

## 6. PORTFOLIO RULES (Hard Constraints)

### 6.1 Position Limits
```
✅ REQ-074: Maximum 15 stocks at ALL times
✅ REQ-075: Adding new stock = must drop one
✅ REQ-076: No position above 20% of portfolio
✅ REQ-077: No position below 1% of portfolio
           (exit instead — too small to matter)
✅ REQ-078: Rebalancing trigger = 5% drift from target
```

### 6.2 Tier System & Target Allocations
```
Tier 1 — Core Reasonable Valuation (8-13%):
  MSFT:  13%
  GOOGL: 11%
  ASML:  10%
  TSM:    8%

Tier 2 — Core Stretched Valuation (8%):
  NVDA:   8%

Tier 3 — Growth + Catalyst (4-7%):
  AMZN:   7%
  ISRG:   6%
  VRT:    6%
  EME:    5%
  CRWD:   5%
  MRVL:   4%

Tier 4 — Defensive + Hedge (3-4%):
  BRK-B:  4%
  CVX:    4%
  MPLX:   3%
  GLD:    3%

EXIT:
  SIVR:   0% (sell remaining 15 shares)
```

### 6.3 Buy Rules
```
✅ REQ-079: Entry signal = trigger 3 of 5:
           □ Price ≤ buy limit target
           □ RSI ≤ 45
           □ Price within 5% of 200-day MA
           □ MACD bullish crossover forming
           □ Sector not in broad downtrend

✅ REQ-080: Buy limits based on technical analysis
✅ REQ-081: Limits sized for 51% fill probability
✅ REQ-082: Time horizon applied (currently 6 months)
```

### 6.4 Sell Rules
```
✅ REQ-083: PRIMARY: Is business thesis intact?
           YES = Do NOT sell regardless of price
           NO  = Sell regardless of price

✅ REQ-084: GLOBAL: Trigger 2 of 5:
           □ Price < 200MA for 10+ consecutive days
           □ RSI < 38 AND trending lower
           □ Earnings miss 2 consecutive quarters
           □ Underperforms SPY >15% over 6 months
           □ Down >25% from cost basis, no recovery

✅ REQ-085: NEVER sell on headlines alone
✅ REQ-086: NEVER sell on price drop alone
✅ REQ-087: NEVER sell during market panic
           (TTD lesson — cost $8,000+)
✅ REQ-088: Flag for review if underperforms
           2 consecutive monthly reviews = SELL
```

### 6.5 Hedging Rules
```
✅ REQ-089: Total hedge allocation 14-19%
✅ REQ-090: CVX = geopolitical/Hormuz hedge
✅ REQ-091: BRK-B = market/recession hedge
✅ REQ-092: GLD = Taiwan/AI unwind hedge
✅ REQ-093: MPLX = income/energy hedge
✅ REQ-094: Never over-hedge a growth portfolio
```

### 6.6 Stock Selection Filter
```
✅ REQ-095: Every stock must pass AI layer cake test:
           Layer 1: Chips (NVDA, TSM, MRVL)
           Layer 2: Equipment (ASML)
           Layer 3: Power/Cooling (VRT, EME)
           Layer 4: Cloud/Software (MSFT, GOOGL, AMZN)
           Layer 5: Applications (ISRG, CRWD)
           OR: Geopolitical hedge (CVX, GLD)
           OR: Market hedge (BRK-B)
           OR: Income (MPLX)

✅ REQ-096: Ask before any new position:
           "Does this get me closer to $1M by 2035?"
```

---

## 7. COMPLIANCE RULES

```
✅ REQ-097: 30 calendar day restriction per ticker
✅ REQ-098: Both directions restricted:
           BUY → cannot SELL for 30 days
           SELL → cannot BUY for 30 days
✅ REQ-099: Per ticker ONLY — others unaffected
✅ REQ-100: ETFs EXEMPT: GLD, SIVR
✅ REQ-101: Bot auto-blocks restricted trades
✅ REQ-102: Restriction history in 9_compliance.md
```

---

## 8. TECH STACK

### Chosen Stack — Final
```
Interface:     Telegram Bot
Language:      Python 3.10+
AI Layer:      Gemini API (gemini-2.5-flash)
               Package: google-generativeai==0.3.2
               Pay-as-you-go — ~$0/month at current usage
Data:          yfinance (live prices + technicals)
Memory:        GitHub private repo (.md files)
Hosting:       GCP VM (current) OR Railway (free tier)
Scheduling:    APScheduler
Trading:       Manual on Robinhood
               (bot advises, human executes)
```

### Why This Stack
```
Telegram:   Always on phone, persistent, reliable
Python:     Simple, well-documented, easy to maintain
Gemini API: Already paying $20/month Google One
            Free API tier covers bot usage
yfinance:   Free, reliable price data
GitHub:     Free, version controlled, persistent memory
            Solves the Gemini memory problem
Railway:    Free hosting, auto-deploys from GitHub
Robinhood:  Existing account, no migration needed
```

### What We Chose NOT To Use
```
❌ Alpaca API — would need to move from Robinhood
❌ Claude Code autonomous bot — requires auto-trading
               violates compliance rules
❌ Robinhood unofficial API — against ToS, risky
❌ Database (SQL/MongoDB) — overkill, .md files enough
❌ Redis — unnecessary complexity
❌ Docker — unnecessary for simple bot
```

---

## 9. .MD FILE STRUCTURE

```
GitHub repo: kiko (PRIVATE)

data/
├── 1_holdings.md      Current positions + values
├── 2_allocations.md   Current vs target %
├── 3_buy_limits.md    Limit order targets + TA basis
├── 4_sell_rules.md    Exit rules + triggers
├── 5_thesis.md        Why I own each stock
├── 6_goal_tracker.md  $1M progress + projections
├── 7_watchlist.md     Stocks being tracked
├── 8_trade_log.md     Every trade + lessons learned
└── 9_compliance.md    30-day restrictions tracker

bot/
├── main.py            Entry point + scheduler
├── commands.py        All /commands + free-form chat handler
├── routines.py        5 daily + 1 quarterly auto-routines
├── prices.py          yfinance data fetching
├── compliance.py      30-day rule checker
├── calculations.py    CAGR, allocations, projections
├── signals.py         Buy/sell signal detection
├── github_sync.py     Read/write .md files
└── ai_chat.py         Gemini AI free-form chat (context, history, safety)

config/
└── settings.py        All constants + credentials

REQUIREMENTS.md        ← THIS FILE
SETUP.md               Setup instructions
README.md              Project overview
```

---

## 10. TELEGRAM COMMANDS

### Implemented
```
/start          → Command menu
/portfolio      → Full holdings table + E/X prices sorted by drift
/rebalance      → Rebalancing plan with dollar amounts
/holdings       → Shares, live prices, values, G/L%
/trade          → Log a trade (compliance-checked)
/compliance     → Active restrictions
/clearance      → Check one ticker
/goal           → $1M progress + projections
/cagr           → Actual vs required CAGR dashboard
/limits         → GBM buy/sell limits vs live prices
/signals        → Full multi-factor signal scan
/stock          → Price + RSI + 50/200-day MAs + trend
/thesis         → Investment thesis lookup
/cash           → Cash position (/cash add <amount>, /cash set <amount>)
/privacy        → Hide/show dollar amounts (demo mode)
/update_sigmas  → Recalculate BUY_LIMIT_SIGMAS from 2-year history

Free-form chat  → Any message (no / prefix) → Gemini AI with full context
                  Reads all 9 .md files from GitHub on every message
                  Multi-turn conversation history (up to 20 turns)
                  Rate limited (5s between messages)
                  Analysis only — user must /trade to execute
```

### Backlog (not yet built)
```
/watchlist   → Watchlist status command
/log         → Recent trade history
/pnl         → Realized P&L
Chart images → Portfolio pie chart, goal projection chart
```

---

## 11. OUT OF SCOPE

```
These were considered and REJECTED:

❌ Automated trade execution
   Reason: Compliance rules require manual approval
           Robinhood has no official API

❌ Crypto trading
   Reason: Outside investment thesis

❌ Options trading
   Reason: Outside investment thesis, higher risk

❌ Short selling
   Reason: Outside investment thesis

❌ Margin trading
   Reason: Outside risk tolerance

❌ Multiple portfolios
   Reason: Single Robinhood account only

❌ Tax optimization engine
   Reason: Use accountant for tax advice

❌ Retirement account tracking
   Reason: Separate account, different rules

❌ Social trading / copying others
   Reason: Own research only

❌ Crypto ETFs (IBIT etc)
   Reason: Not in current thesis
```

---

## 12. OPEN QUESTIONS

```
❓ OQ-001: When to move contributions beyond
           5 years if goal is off track?
           → Reassess January 2031

❓ OQ-002: What happens if MPLX thesis
           improves — add back to growth?
           → Review quarterly

❓ OQ-003: When to extend timeline to 2037
           if CAGR falls below 13%?
           → Decision point: January 2028

❓ OQ-004: Should EME replace any existing
           position or use open slot?
           → Using 15th open slot

❓ OQ-005: How to handle stock splits
           in holdings tracking?
           → Manual update via /trade

❓ OQ-006: Dividend reinvestment tracking?
           → Log as /trade buy for now
```

---

## 13. BEHAVIORAL RULES (Non-Negotiable)

```
✅ Never sell on emotion
✅ Never sell on headlines
✅ Never sell during market panic (TTD lesson)
✅ Deploy cash quickly — idle cash costs compounding
✅ Time in market > timing the market (MSFT proof)
✅ Hold winners without trimming just because large
✅ Cut losers when thesis breaks not price drops
✅ Concentrate in best ideas
✅ Think in years not months
✅ Let compounding do the work
✅ Every decision must answer:
   "Does this get me closer to $1M by 2035?"
```

---

## 14. CREDENTIALS NEEDED

```
✅ Telegram Bot Token    → from @BotFather
✅ Telegram Chat ID      → from @userinfobot
✅ GitHub PAT Token      → aistudio.google.com
✅ GitHub Repo           → kiko (private)
✅ Gemini API Key        → aistudio.google.com
```

---

## 15. CHANGE LOG

```
Apr 24, 2026 — Initial requirements created
  - Core architecture decided
  - Tech stack finalized
  - All portfolio rules documented
  - Compliance rules confirmed
  - Free-form chat added as key requirement
  - Gemini API chosen over Claude API
  - Railway chosen as hosting
  - Required CAGR corrected to 14.9%
    (contributions started Jan 2026 not May)

Apr 30, 2026 — Required CAGR recalculated to 16.8%
  - Previous 14.9% had arithmetic error in 2035 projection row
  - Recalculated from $147,862 with $84K remaining contributions
  - 16.8% CAGR reaches $1,006,514 by December 2035

Apr 26, 2026 — Free-form chat clarified
  - Confirmed Telegram bot = co-pilot not autopilot
  - Confirmed Gemini free tier sufficient
  - Confirmed manual Robinhood execution
  - research.py module added to build list

May 10, 2026 — google-generativeai added to requirements.txt
  - Package was missing from requirements.txt causing import failure on GCP
  - Fixed: google-generativeai==0.3.2 now listed explicitly
  - GCP deployment: activate bot_env venv, then pip install -r requirements.txt

May 10, 2026 — Gemini AI free-form chat shipped (ai_chat.py)
  - Implemented as ai_chat.py (not research.py)
  - Model: gemini-2.5-flash (gemini-1.5-flash deprecated)
  - Reads all 9 GitHub .md files on every message for full context
  - Multi-turn conversation history (up to 20 turns, trims at 15)
  - Rate limiting: 5s between messages
  - Safety filters: blocks auto-execution claims
  - Telegram message splitting for responses >4000 chars
  - Free-form MessageHandler wired in main.py after all CommandHandlers
```

---

## 16. QUICK REFERENCE — WHERE ARE WE NOW?

### Built ✅
```
✅ All 9 .md portfolio files
✅ main.py (bot entry + scheduler + MessageHandler for free-form chat)
✅ commands.py (16 commands + cmd_chat handler)
✅ routines.py (5 daily + 1 quarterly schedules)
✅ prices.py (yfinance)
✅ compliance.py (30-day checker)
✅ calculations.py (CAGR, allocations)
✅ signals.py (buy/sell detection)
✅ github_sync.py (GitHub r/w)
✅ ai_chat.py (Gemini AI free-form chat with full .md context)
✅ settings.py (all constants including Gemini chat config)
✅ requirements.txt
✅ REQUIREMENTS.md (this file)
✅ Credentials configured (.env)
✅ Bot deployed and live on GCP VM
```

### To Build Next 🔲
```
🔲 /watchlist command
🔲 /log command (recent trade history)
🔲 Chart images (matplotlib)
```

### Credentials Status ✅
```
✅ Telegram bot token    → configured
✅ Telegram chat ID      → configured
✅ GitHub repo           → kiranchowdarykomati/kiko-portfolio-assistant
✅ GitHub PAT            → configured
✅ Gemini API key        → configured (aistudio.google.com)
```

---

## 17. V1 SCOPE — FROZEN

```
⚠️ THIS IS LOCKED
No new features until ALL of these work

V1 = Bot is live and does these
     5 things reliably:

1. /portfolio
   Shows allocation gaps vs targets
   Shows overweight/underweight
   Shows compliance status
   Shows next recommended action
   Does NOT duplicate Robinhood data
   (Robinhood shows prices/values)

2. /trade
   Logs buy/sell correctly
   Updates holdings.json
   Checks compliance before logging
   Locks ticker for 30 days after trade
   Confirms portfolio impact

3. /compliance
   Shows active 30-day restrictions
   Shows unlock dates
   ETFs always shown as exempt

4. /goal
   Shows $1M progress
   Shows required vs actual CAGR
   Shows year-by-year projection
   Shows contribution status

5. Morning briefing at 8AM ET
   Arrives automatically Mon-Fri
   Shows allocation gaps
   Shows compliance restrictions
   Shows limit order distances
   No manual trigger needed

DEFINITION OF DONE:
All 5 work reliably for 7 consecutive days
Zero crashes
Correct data every time
```

---

## 18. V1 BACKLOG
### Ideas captured but NOT in V1 scope

```
These are good ideas
They are NOT distractions
They go here until V1 is live

FEATURES:
🔲 Chart images via matplotlib
   Send portfolio pie chart to Telegram
   Send goal projection chart
   Send individual stock charts

🔲 research.py — Gemini AI integration
   /research NVDA deep dive
   /ask free-form questions (legacy — replaced by free-form chat)
   Full portfolio context sent to Gemini

✅ Free-form chat handler (DONE — May 2026)
   Any message answered by Gemini
   Context loaded from .md files
   Multi-turn conversation history
   Rate limiting + safety filters
   Analysis-only (no auto-execution)

🔲 /signals command
   Full technical signal scan
   All 15 stocks checked
   Buy/sell/watch categorized

🔲 /watchlist command
   Show watchlist status
   Distance from buy triggers

🔲 /log command
   Recent trade history
   Realized P&L summary

🔲 /projection command
   Visual goal projection
   Different CAGR scenarios

🔲 holdings.json persistent state
   Replace hardcoded HOLDINGS dict
   Survives bot restarts

🔲 Google Sheets integration
   Visual holdings dashboard
   Edit holdings on phone

TECHNICAL IMPROVEMENTS:
🔲 Error handling improvements
   Graceful failure messages
   Retry logic for API calls

🔲 Logging system
   Track all bot activity
   Debug issues easily

🔲 Rate limit handling
   yfinance rate limit recovery
   Gemini API rate limit handling

🔲 Unit tests
   Test compliance logic
   Test calculations
   Test trade entry
```

---

## 19. V2 — MULTI-USER PLATFORM
### Future vision — do not build until V1 is stable

```
⚠️ DO NOT BUILD THIS YET
Capture here so ideas aren't lost
Revisit when V1 has been running
for at least 3 months
```

### V2 Vision
```
Any user can:
1. Find the bot on Telegram
2. Register with /start
3. Set their own goal
4. Add their own portfolio
5. Get personalized tracking
6. Follow their own rules
```

### V2 Architecture
```
Single Telegram bot (@KiKoBot)
Each user identified by Telegram chat ID
Per-user data stored in database
Bot logic remains the same
Only data source changes
```

### V2 User Onboarding Flow
```
/start → Bot asks 5 setup questions:
Q1: What is your goal amount?
Q2: What is your target date?
Q3: Monthly contribution amount?
Q4: Current portfolio value?
Q5: Add holdings manually or upload CSV?

Bot calculates required CAGR
Bot creates user profile
Bot starts tracking immediately
```

### V2 Data Storage
```
Replace GitHub .md files with database

Best options:
Option A: Firebase (Google) ← preferred
  ✅ Free tier generous
  ✅ Real-time updates
  ✅ Simple Python SDK
  ✅ Already in Google ecosystem

Option B: Supabase
  ✅ Free tier
  ✅ PostgreSQL
  ✅ Open source

Per-user data structure:
{
  user_id: telegram_chat_id,
  goal: {amount, date, contribution, cagr},
  holdings: {TICKER: {shares, avg_cost}},
  allocations: {TICKER: target_pct},
  compliance: {restrictions, etf_list},
  trade_log: [],
  created: date
}
```

### V2 Tier Model
```
Free tier:
✅ Track up to 10 stocks
✅ Basic /portfolio command
✅ Goal tracking
✅ Manual trade entry
✅ Compliance tracking

Premium tier ($5-10/month):
✅ All 15 stocks
✅ AI research (Gemini)
✅ Signal scanning
✅ 5 daily briefings
✅ Advanced rebalancing
✅ Chart images
```

### V2 Regulatory Considerations
```
⚠️ Important — research before launching

If giving investment advice for
compensation = requires license
in India (SEBI) and most countries

Safe approaches:
Option A: Educational only
          "This is not financial advice"
          Show data, not recommendations

Option B: User defines their own rules
          Bot enforces THEIR rules
          Not your advice

Option C: SEBI registration
          If going fully commercial

Decision point: Consult a lawyer
before charging any users
```

### V2 Migration Path
```
V1 (now):
Personal bot, you only
GitHub .md files
Hardcoded settings

V1.5 (3-6 months after V1 stable):
Add user registration
Store in simple JSON per user
2-5 beta users (friends/family)
Free, no monetization yet

V2 (6-12 months):
Proper database (Firebase)
Multiple users
Consider free/premium model
Regulatory research done

V3 (12+ months):
Web portal for onboarding
Mobile-friendly dashboard
Potential monetization
```

### V2 Key Design Principle
```
Build V1 so V2 is easy to add:

✅ Never hardcode user-specific data
✅ Always pass user_id to functions
✅ Keep settings separate from logic
✅ Use functions not global variables

If V1 follows these rules:
V2 = change the data source
     not rewrite the logic
```

---

## 20. DATA STORAGE STRATEGY

### Current — JSON Files (V1)
```
Who reads it:
  Code writes → JSON
  Human reads → .md
  Both need   → JSON for data + .md for narrative

JSON Files (code reads/writes):
  data/json/holdings.json      ← positions + shares
  data/json/goal_tracker.json  ← CAGR + snapshots
  data/json/trade_log.json     ← every trade
  data/json/compliance.json    ← 30-day restrictions
  data/json/buy_limits.json    ← limit prices

.md Files (human reads):
  data/md/4_sell_rules.md      ← exit rules
  data/md/5_thesis.md          ← why I own each stock
  data/md/7_watchlist.md       ← research notes
  data/md/3_buy_limits.md      ← limits with TA notes
```

### CAGR Auto-Update Rule
```
Required CAGR recalculates:
✅ After every /trade command
✅ Every morning at 8AM routine
✅ Always accounts for:
   - Current portfolio value (live prices)
   - Remaining contributions ($1,500/month)
   - Time remaining to Dec 31, 2035

Shows direction in morning brief:
🟢 Required CAGR: 16.5% ↓ (was 16.8%)
🔴 Required CAGR: 17.1% ↑ (was 16.8%)

Stores weekly snapshots in goal_tracker.json:
{
  "weekly_snapshots": [
    {"date": "2026-04-28", "value": 149234, "cagr": 14.7},
    {"date": "2026-04-21", "value": 147862, "cagr": 14.9}
  ]
}
```

### Database Migration Thresholds
```
Stay on JSON until ANY of these hit:

□ More than 5 users
□ Need complex historical queries
□ Trade log exceeds 500 entries
□ Data loss due to race conditions
□ Start charging users

Migration path:
Phase 1 (Now — V1):
  JSON files on GitHub
  1 user, simple, free

Phase 2 (V1.5 — 3-6 months):
  Per-user JSON files
  user_123456.json
  2-5 beta users

Phase 3 (V2 — 6-12 months):
  SQLite database
  Single file, no server
  5-50 users
  Built into Python

Phase 4 (V2+ — 12+ months):
  PostgreSQL or Firebase
  50+ users
  Charging money

Why SQLite next:
✅ Still a file like JSON
✅ No separate server needed
✅ Handles multiple users safely
✅ Supports complex queries
✅ Easy to migrate to PostgreSQL

Design JSON cleanly now:
Each JSON file = one future database table
Each JSON key = one future database column
Clean JSON today = easy migration later
```

---

## 21. RULES FOR MANAGING THIS DOCUMENT

```
WHEN TO UPDATE:
✅ A requirement changes
✅ A decision is made
✅ Something is built (move to ✅)
✅ A new idea comes up (add to backlog)
✅ V1 scope changes (rare, needs review)

WHEN NOT TO UPDATE:
❌ Mid-build when you get a new idea
   (add to backlog instead)
❌ To add features to V1 scope
   (V1 scope is frozen)
❌ Without reviewing current scope first

NEW IDEA PROTOCOL:
Got a new idea?
→ Ask: "Is this needed for V1?"
→ YES: Check if it conflicts with frozen scope
→ NO:  Add to Section 18 (V1 Backlog)
→ FUTURE: Add to Section 19 (V2)
→ Never start building until it's documented here
```

---

*This document is the single source of truth.
Update it whenever requirements change.
Read it before every build session.
New ideas go to backlog, not into current build.*
