# KiKo — Technical Documentation
**Kiran Komati's Portfolio Assistant**
Version 1.0 | April 2026

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [Data Flow](#3-data-flow)
4. [Component Breakdown](#4-component-breakdown)
5. [Trade Lifecycle](#5-trade-lifecycle)
6. [Compliance Engine](#6-compliance-engine)
7. [Scheduled Routines](#7-scheduled-routines)
8. [File Structure](#8-file-structure)
9. [Data Storage Strategy](#9-data-storage-strategy)
10. [Portfolio Rules](#10-portfolio-rules)
11. [Command Reference](#11-command-reference)
12. [Deployment Guide](#12-deployment-guide)
13. [Future Roadmap](#13-future-roadmap)

---

## 1. Project Overview

KiKo is a personal Telegram-based portfolio management bot designed to help Kiran Komati track and manage a $1,000,000 investment goal by December 31, 2035.

### Goal Parameters

| Parameter | Value |
|-----------|-------|
| Target | $1,000,000 |
| Deadline | December 31, 2035 |
| Starting Value | $147,862 (April 2026) |
| Required CAGR | 18.0% target (floor 16.8%, stretch 20.0%) |
| Monthly Contribution | $1,500 |
| Contribution Period | January 2026 → December 2030 |
| Total Contributions | $90,000 |

### Why KiKo Was Built

The previous approach using Gemini had three critical failures: no persistent memory between sessions, no compliance tracking, and no rebalancing system. KiKo solves all three.

---

## 2. System Architecture

```mermaid
graph TB
    User["👤 Kiran (You)"]
    Telegram["📱 Telegram App"]
    KiKo["🤖 KiKo Bot Python"]
    GitHub["🗄️ GitHub Repo Memory Layer"]
    yFinance["📈 yfinance Yahoo Finance"]
    Railway["☁️ Railway Hosting"]
    Scheduler["⏰ APScheduler 5 Daily + 1 Quarterly Routines"]

    User -->|"Sends commands /portfolio /trade"| Telegram
    Telegram -->|"Webhook/Polling"| KiKo
    KiKo -->|"Reads .md files"| GitHub
    KiKo -->|"Writes .md files"| GitHub
    KiKo -->|"Live prices + technicals"| yFinance
    KiKo -->|"Sends responses"| Telegram
    Railway -->|"Hosts 24/7"| KiKo
    Scheduler -->|"Triggers 5x daily"| KiKo
```

### Key Design Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| Interface | Telegram | Always on phone, free, push notifications |
| Memory | GitHub .md files | Free, version controlled, persistent |
| Prices | yfinance | Free, no API key needed |
| Hosting | Railway | Free tier, auto-deploys from GitHub |
| Trading | Manual on Robinhood | Compliance requires manual approval |

---

## 3. Data Flow

### Command Flow

```mermaid
sequenceDiagram
    participant U as You
    participant T as Telegram
    participant K as KiKo
    participant G as GitHub
    participant Y as yfinance

    U->>T: /portfolio
    T->>K: Command received
    K->>Y: Fetch live prices 15 stocks
    Y-->>K: Prices returned
    K->>G: Read holdings .md
    G-->>K: Holdings data
    K->>K: Calculate allocations + diffs
    K-->>T: Formatted portfolio table
    T-->>U: KiKo Portfolio message
```

### Trade Flow

```mermaid
sequenceDiagram
    participant U as You
    participant T as Telegram
    participant K as KiKo
    participant C as Compliance
    participant G as GitHub

    U->>T: /trade buy NVDA 10 208.50
    T->>K: Trade command
    K->>C: Check 30-day restriction
    alt Ticker is restricted
        C-->>K: BLOCKED
        K-->>T: Restriction message + unlock date
        T-->>U: Cannot trade until date
    else Ticker is clear
        C-->>K: Clear to trade
        K->>K: Update holdings
        K->>G: Update 1_holdings.md
        K->>G: Append to 8_trade_log.md
        K->>G: Update 9_compliance.md
        K->>K: Recalculate CAGR
        K-->>T: Trade confirmed + impact
        T-->>U: Trade confirmation message
    end
```

---

## 4. Component Breakdown

```mermaid
graph LR
    subgraph "Entry Point"
        main["main.py Bot startup + Scheduler"]
    end

    subgraph "Command Layer"
        commands["commands.py 12 Telegram commands"]
    end

    subgraph "Business Logic"
        compliance["compliance.py 30-day rule checker"]
        calculations["calculations.py CAGR + Allocations"]
        signals["signals.py Buy/sell detection"]
        routines["routines.py 5 daily + 1 quarterly schedules"]
    end

    subgraph "Data Layer"
        prices["prices.py yfinance wrapper"]
        github["github_sync.py Read/write .md files"]
    end

    subgraph "Config"
        settings["settings.py Constants + .env reader"]
    end

    main --> commands
    main --> routines
    commands --> compliance
    commands --> calculations
    commands --> prices
    commands --> github
    routines --> signals
    routines --> prices
    routines --> github
```

### File Responsibilities

| File | Responsibility |
|------|---------------|
| `main.py` | Bot entry point, scheduler setup |
| `commands.py` | All Telegram command handlers |
| `ai_chat.py` | Gemini API integration, context building, safety filters |
| `compliance.py` | 30-day restriction checking |
| `calculations.py` | CAGR, allocations, projections |
| `signals.py` | Buy/sell signal detection |
| `routines.py` | 5 daily + 1 quarterly scheduled tasks |
| `prices.py` | Market data via yfinance |
| `github_sync.py` | GitHub file read/write |
| `settings.py` | Configuration constants |

---

## 5. Trade Lifecycle

```mermaid
flowchart TD
    A["You type: /trade buy NVDA 10 208.50"] --> B["Parse command"]
    B --> C{"Is ticker an ETF?"}
    C -->|"Yes GLD/SIVR"| D["ETF Exempt — No compliance check"]
    C -->|"No"| E{"Check 30-day restriction"}
    E -->|"Restricted"| F["BLOCKED — Show unlock date"]
    E -->|"Clear"| G{"Check position limits"}
    G -->|"Would exceed 20%"| H["Warning — Position too large"]
    G -->|"Within limits"| I["Execute trade — Update holdings"]
    D --> I
    I --> J["Update 1_holdings.md"]
    I --> K["Append 8_trade_log.md"]
    I --> L["Update 9_compliance.md — Lock 30 days"]
    I --> M["Recalculate CAGR"]
    J & K & L & M --> N["Push all changes to GitHub"]
    N --> O["Send confirmation to Telegram"]
```

---

## 6. Compliance Engine

```mermaid
flowchart TD
    A["Ticker + Trade Log"] --> B{"Is ETF? GLD or SIVR"}
    B -->|"Yes"| C["Always exempt — Trade freely"]
    B -->|"No"| D["Find last trade for this ticker"]
    D --> E{"Any prior trades?"}
    E -->|"No"| F["No history — Clear to trade"]
    E -->|"Yes"| G["Calculate days since last trade"]
    G --> H{"Days since less than 30?"}
    H -->|"Yes"| I["RESTRICTED — Show unlock date"]
    H -->|"No"| J["CLEAR — 30 days have passed"]
```

### Compliance Rules

| Rule | Detail |
|------|--------|
| Restriction window | 30 calendar days |
| Direction | Both BUY→SELL and SELL→BUY |
| Scope | Per ticker only |
| ETF exemption | GLD, SIVR always free |
| Cross-ticker | Completely unaffected |

---

## 7. Scheduled Routines

```mermaid
flowchart LR
    S["APScheduler\nMon-Fri"] --> R1["8:00 AM ET\n6:30 PM IST\nPre-Market Brief"]
    S --> R2["9:35 AM ET\n8:05 PM IST\nMarket Open Check"]
    S --> R3["12:30 PM ET\n11:00 PM IST\nMidday Signal Scan"]
    S --> R4["4:05 PM ET\n2:35 AM IST\nEnd of Day Summary"]
    S --> R5["Fri 4:30 PM ET\nFri 3:00 AM IST\nWeekly Review"]
    Q["Quarterly\nJan/Apr/Jul/Oct"] --> R6["1st 9:00 AM ET\nSigma Update"]
```

### Routine Details

| Routine | Time ET | Time IST | What It Does |
|---------|---------|----------|-------------|
| Pre-Market | 8:00 AM | 6:30 PM | Compliance check, limit alerts |
| Market Open | 9:35 AM | 8:05 PM | Opening moves, limit triggers |
| Midday Scan | 12:30 PM | 11:00 PM | Signal check, sell alerts |
| End of Day | 4:05 PM | 2:35 AM | P&L summary, GitHub sync |
| Weekly Review | Fri 4:30 PM | Fri 3:00 AM | Full scan, next week plan |
| Quarterly Update | 1st of Qtr 9:00 AM | 1st of Qtr 7:30 PM | Recalculate volatility sigmas |

---

## 8. File Structure

```
kiko-portfolio-assistant/
├── main.py                  Entry point + scheduler
├── requirements.txt         Python dependencies
├── README.md                Project overview
├── REQUIREMENTS.md          Master requirements (21 sections)
├── DOCUMENTATION.md         This file
├── CLAUDE.md                Claude Code context
├── SETUP.md                 Step-by-step setup guide
├── .gitignore               Protects .env
├── .env                     Secrets — local only, never commit
│
├── config/
│   └── settings.py          All constants, reads from .env
│
├── bot/
│   ├── commands.py          16 Telegram commands + free-form chat handler
│   ├── ai_chat.py           Gemini AI chat (context builder, history, safety filters)
│   ├── routines.py          5 daily + 1 quarterly scheduled routines
│   ├── compliance.py        30-day trading rule checker
│   ├── prices.py            yfinance price fetching
│   ├── signals.py           Buy/sell signal detection
│   ├── calculations.py      CAGR, allocations, projections
│   └── github_sync.py       Read/write GitHub .md files
│
└── data/
    ├── 1_holdings.md        Current positions
    ├── 2_allocations.md     Current vs target %
    ├── 3_buy_limits.md      Limit order targets + TA basis
    ├── 4_sell_rules.md      Exit rules (human readable)
    ├── 5_thesis.md          Why each stock is owned
    ├── 6_goal_tracker.md    $1M progress + projections
    ├── 7_watchlist.md       Stocks being tracked
    ├── 8_trade_log.md       Every trade recorded
    └── 9_compliance.md      30-day restriction tracker
```

---

## 9. Data Storage Strategy

```mermaid
flowchart LR
    subgraph "JSON — Code reads/writes"
        H["holdings.json Positions + shares"]
        GT["goal_tracker.json CAGR + snapshots"]
        TL["trade_log.json Every trade"]
        CL["compliance.json 30-day restrictions"]
        BL["buy_limits.json Limit prices"]
    end

    subgraph "Markdown — Human reads"
        SR["4_sell_rules.md Exit rules"]
        TH["5_thesis.md Investment thesis"]
        WL["7_watchlist.md Research notes"]
    end

    subgraph "Migration Path"
        J["JSON Now — V1"] -->|"5+ users"| S["SQLite V2"]
        S -->|"50+ users"| P["PostgreSQL V3"]
    end
```

---

## 10. Portfolio Rules

### Tier System & Allocations

| Tier | Stocks | Target % Each |
|------|--------|--------------|
| Tier 1 — Core Reasonable | MSFT, GOOGL, ASML, TSM | 8-13% |
| Tier 2 — Core Stretched | NVDA | 8% |
| Tier 3 — Growth | AMZN, ISRG, VRT, EME, CRWD, MRVL | 4-7% |
| Tier 4 — Hedge | BRK-B, CVX, MPLX, GLD | 3-4% |
| EXIT | SIVR | 0% |

### Buy Signal Logic

```mermaid
flowchart TD
    A["Check ticker"] --> B["Count buy signals"]
    B --> C{"RSI less than 45?"}
    B --> D{"Near 200-day MA support?"}
    B --> E{"Underweight more than 5%?"}
    B --> F{"Bullish trend?"}
    B --> G{"Price at or below buy limit?"}
    C & D & E & F & G --> H{"3 or more signals triggered?"}
    H -->|"Yes"| I["BUY SIGNAL"]
    H -->|"No"| J["Wait"]
```

### Sell Decision Tree

```mermaid
flowchart TD
    A["Evaluate position"] --> B{"Is business thesis intact?"}
    B -->|"NO"| C["SELL regardless of price"]
    B -->|"YES"| D["Check technical signals"]
    D --> E{"2 of 5 signals triggered?"}
    E -->|"Yes"| F["Flag for review"]
    E -->|"No"| G["HOLD"]
    F --> H{"Flagged 2 consecutive months?"}
    H -->|"Yes"| C
    H -->|"No"| I["Monitor closely"]
```

---

## 11. Command Reference

### Portfolio Commands

| Command | Description |
|---------|-------------|
| `/portfolio` | Allocation gaps, drift indicators, E/X entry/exit prices |
| `/holdings` | Shares, live prices, values, G/L% vs Robinhood avg cost |
| `/allocation` | Current vs target allocation drift |
| `/rebalance` | Today's buy/sell recommendations |
| `/cash` | Available cash position |

### Trading Commands

| Command | Example |
|---------|---------|
| `/trade buy TICKER SHARES PRICE` | `/trade buy NVDA 10 208.50` |
| `/trade sell TICKER SHARES PRICE` | `/trade sell TSM 26 388.00` |
| `/limits` | All buy/sell limits + distance |

### Goal & Research Commands

| Command | Description |
|---------|-------------|
| `/goal` | $1M progress, CAGR, projections |
| `/cagr` | Actual CAGR vs required rate to hit $1M |
| `/stock TICKER` | Live price + RSI + MA technicals |
| `/thesis TICKER` | Investment thesis for that stock |
| `/signals` | Buy/sell signals across all positions |

### AI Analysis (Free-Form Chat)

**Natural Language Portfolio Analysis with Gemini AI**

Just type a question (no `/` prefix needed):
- "Should I buy more NVDA?"
- "Is CRWD underweight?"
- "Am I on track for $1M?"
- "What's my allocation drift?"

**How it works:**
1. Type any natural language question (no `/` prefix)
2. Gemini AI (`gemini-2.5-flash`) fetches all 9 GitHub `.md` files fresh on every message
3. Builds full context: live holdings, allocations, signals, compliance, goal progress
4. Responds with analysis and recommendations
5. **Analysis only** — user must `/trade` to execute any trades
6. Multi-turn conversation history maintained (last 20 turns, trims to 15)
7. Rate limited: 5 seconds between messages
8. Long responses split automatically (Telegram 4096-char limit)
9. Safety filters block any response that implies auto-execution

### Compliance Commands

| Command | Example |
|---------|---------|
| `/compliance` | All active restrictions |
| `/clearance TICKER` | `/clearance NVDA` |

---

## 12. Deployment Guide

### Local Development

```bash
git clone https://github.com/kiranchowdarykomati/kiko-portfolio-assistant.git
cd kiko-portfolio-assistant
pip install -r requirements.txt
python main.py
```

### Deploy To Railway

```mermaid
flowchart LR
    A["git push to GitHub"] --> B["Railway detects commit"]
    B --> C["Railway builds Python env"]
    C --> D["Railway injects env variables"]
    D --> E["python main.py starts"]
    E --> F["KiKo runs 24/7"]
```

**Steps:**
1. Go to railway.app
2. New Project → Deploy from GitHub
3. Select `kiko-portfolio-assistant`
4. Add environment variables
5. Deploy — KiKo runs 24/7

### Environment Variables

| Variable | Where To Get |
|----------|-------------|
| `TELEGRAM_TOKEN` | @BotFather on Telegram |
| `TELEGRAM_CHAT_ID` | @userinfobot on Telegram |
| `GITHUB_TOKEN` | GitHub → Settings → Developer Settings → Fine-grained tokens |
| `GITHUB_REPO` | `kiranchowdarykomati/kiko-portfolio-assistant` |
| `GEMINI_API_KEY` | aistudio.google.com |

---

## 13. Future Roadmap

```mermaid
flowchart LR
    V1["V1 Now\nBot running\n/portfolio working\nCompliance live"] -->
    V1C["V1 Complete\nDeployed Railway\n7 days stable\nMorning briefing"] -->
    V1B["V1 Backlog\nChart images"] -->
    V15["V1.5\nholdings.json\n2-5 beta users"] -->
    V2["V2\nSQLite DB\nMulti-user\nFree/premium"] -->
    V3["V3\nWeb portal\nMobile dashboard\nMonetization"]
```

### V1 Backlog Priority

| Feature | Status | Priority |
|---------|--------|----------|
| `ai_chat.py` Gemini free-form chat | ✅ Done | — |
| `holdings.json` persistent state | ✅ Done | — |
| CAGR auto-update after trades | ✅ Done | — |
| `/signals` command | ✅ Done | — |
| Chart images via matplotlib | 🔲 Backlog | Low |
| `/watchlist` command | 🔲 Backlog | Low |

---

## Appendix — AI Layer Cake Framework

```mermaid
graph TD
    L5["Layer 5 Applications\nISRG Surgical Robotics\nCRWD Cybersecurity"]
    L4["Layer 4 Cloud and Software\nMSFT Azure + Copilot\nGOOGL Cloud + Gemini\nAMZN AWS + Bedrock"]
    L3["Layer 3 Power and Cooling\nVRT Data Center Power\nEME Data Center Construction"]
    L2["Layer 2 Chip Equipment\nASML Only EUV Machine Maker"]
    L1["Layer 1 Chips and Foundry\nNVDA AI Compute\nTSM Foundry for All AI\nMRVL Custom Silicon"]
    H["Hedges\nCVX Geopolitical\nBRK-B Market Ballast\nGLD Taiwan Risk\nMPLX Income"]

    L5 --> L4 --> L3 --> L2 --> L1
    H -.->|"Portfolio Insurance"| L1
```

---

*KiKo — Kiran Komati's Portfolio Assistant*
*Built April 2026 | Goal: $1,000,000 by December 31, 2035*
