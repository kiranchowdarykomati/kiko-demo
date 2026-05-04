# KiKo — $1M by 2035

**Owner:** Personal Investment Portfolio
**Platform:** Robinhood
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
/portfolio     → Full holdings table
/allocation    → Current vs target %
/rebalance     → What to buy/trim today
/cash          → Cash position (/cash add 5000 to deposit, /cash set 12000 to correct)

TRADING
/trade         → Enter a trade
/limits        → All buy limit orders
/signals       → Buy/sell signals

RESEARCH
/stock NVDA    → Deep dive one ticker
/thesis NVDA   → Why you own it
/watchlist     → Stocks being tracked

GOAL
/goal          → $1M progress
/cagr          → Required vs actual CAGR
/projection    → Portfolio value chart

HISTORY
/log           → Recent trades
/pnl           → Realized P&L

COMPLIANCE
/compliance    → All locked tickers
/clearance NVDA → Is NVDA clear to trade?
/unlock        → When restrictions expire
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
*As of April 24, 2026*

| Metric | Value |
|--------|-------|
| Total Value | $147,862 |
| Stocks | $130,593 |
| Cash | $17,269 |
| Positions | 14 active |
| YTD Contributions | $6,000 |
| Progress to $1M | 14.8% |
