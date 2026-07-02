# KiKo — $1M by 2035 (Demo)

> **Demo edition** — portfolio data in `data/` is fictional. Copy `.env.example` to `.env` and use your own Telegram bot, GitHub repo, and API keys. See `SETUP.md` for full instructions.

**Owner:** Personal Investment Portfolio (customize for yourself)
**Platform:** Any broker (manual trade logging)
**Goal:** $1,000,000 by December 31, 2035
**Required CAGR:** 18.0% target | 16.8% floor | 20.0% stretch

---

## Repository Structure

```
kiko/
│
├── data/                      ← All .md portfolio files
│   ├── 1_holdings.md          ← Current positions & values
│   ├── 2_allocations.md       ← Current vs target %
│   ├── 3_buy_limits.md        ← Limit order targets
│   ├── 4_sell_rules.md        ← Exit rules & triggers
│   ├── 5_thesis.md            ← Why I own each stock
│   ├── 6_goal_tracker.md      ← $1M progress tracking
│   ├── 7_watchlist.md         ← Stocks being tracked
│   ├── 8_trade_log.md         ← Every trade recorded
│   └── 9_compliance.md        ← 30-day trading restrictions
│
├── bot/                       ← Python Telegram bot
│   ├── main.py
│   ├── commands.py
│   ├── ai_chat.py
│   ├── prices.py
│   ├── github_sync.py
│   ├── signals.py
│   ├── calculations.py
│   └── compliance.py
│
├── config/
│   └── settings.py
│
└── README.md
```

---

## Bot Commands

```
PORTFOLIO
/portfolio     → Allocation gaps, drift, E/X prices
/holdings      → Shares, prices, values, G/L%
/rebalance     → What to buy/trim today
/cash          → Cash position (/cash add 5000 to deposit, /cash set 12000)

TRADING
/trade buy/sell TICKER SHARES PRICE → Log a trade
/limits        → All buy/sell limits
/signals       → Buy/sell signals

RESEARCH & AI INSIGHTS
/stock NVDA    → Live price + RSI + technicals
/thesis NVDA   → Investment thesis
/cagr          → CAGR tracking
/goal          → $1M progress + projections

💬 FREE-FORM CHAT (Gemini AI)
just type a question (no / needed)
"Should I buy more NVDA?"
"Is CRWD underweight?"
"What's my allocation drift?"
→ Full portfolio context + analysis

COMPLIANCE
/compliance    → All 30-day restrictions
/clearance NVDA → Check if clear to trade

SETTINGS
/privacy       → Hide/show dollar amounts (demo mode)
```

---

## Key Rules Summary

```
✅ Maximum 15 stocks
✅ Required CAGR: 18.0% target (floor 16.8%, stretch 20.0%)
✅ Monthly contribution: $1,500 (Jan 2026 - Dec 2030)
✅ Rebalancing trigger: 5% drift
✅ 30-day compliance rule (per ticker, both directions)
✅ ETFs exempt from compliance (GLD, SIVR)
✅ No position above 20%
✅ No position below 1%
✅ AI layer cake framework for stock selection
✅ Buffett rule: Hold winners, cut broken theses
```

---

## Current Portfolio Snapshot
*As of May 10, 2026*

| Metric | Value |
|--------|-------|
| Positions | 14 active |
| YTD Contributions | $7,500 |
| Progress to $1M | ~13.5% |
