# SETUP.md
# Step-by-Step Setup Guide

## What You're Building
A Telegram bot that:
- Tracks your portfolio vs $1M goal
- Logs trades with compliance checking
- Scans buy/sell signals daily
- Sends 5 scheduled daily briefings
- Stores everything in GitHub .md files

---

## Step 1 — Create Telegram Bot

1. Open Telegram and search for `@BotFather`
2. Send `/newbot`
3. Choose a name: `My KiKo`
4. Choose a username: `myportfolio_tracker_bot`
5. Copy the **API Token** — looks like:
   `7234567890:AAGxxxxxxxxxxxxxxxxxxxxxxxxxxx`
6. Get your Chat ID:
   - Search `@userinfobot` on Telegram
   - Send it any message
   - It returns your numeric Chat ID

---

## Step 2 — Create GitHub Repository

1. Go to github.com → New Repository
2. Name: `kiko-demo` (or fork this repo)
3. Set to **Private** (important!)
4. Initialize with README
5. Create a Personal Access Token:
   - GitHub → Settings → Developer Settings
   - Personal Access Tokens → Fine-grained
   - Give access to your `kiko` repo
   - Permissions: Contents (Read & Write)
   - Copy the token

---

## Step 3 — Upload .md Files to GitHub

Upload all files from `data/` folder to your repo:
```
data/1_holdings.md
data/2_allocations.md
data/3_buy_limits.md
data/4_sell_rules.md
data/5_thesis.md
data/6_goal_tracker.md
data/7_watchlist.md
data/8_trade_log.md
data/9_compliance.md
```

---

## Step 4 — Configure Settings

1. Copy `.env.example` to `.env`
2. Fill in your values:
```
TELEGRAM_TOKEN=your_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
GITHUB_TOKEN=your_github_pat_here
GITHUB_REPO=yourusername/kiko
GEMINI_API_KEY=your_gemini_api_key_here
```

3. Update `config/settings.py` if you need to
   change any portfolio constants

---

## Step 5 — Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Step 6 — Test Locally

```bash
python main.py
```

Open Telegram, find your bot, send `/start`
You should see the command menu.

Test these commands:
```
/portfolio   → Should show your holdings
/goal        → Should show $1M tracker
/compliance  → Should show no restrictions
/clearance NVDA → Should show NVDA is clear
```

---

## Step 7 — Deploy to Railway (Free Hosting)

1. Go to railway.app
2. Sign in with GitHub
3. New Project → Deploy from GitHub repo
4. Select `kiko`
5. Add environment variables:
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `GITHUB_TOKEN`
   - `GITHUB_REPO`
6. Deploy

Bot now runs 24/7 — free tier is enough.

---

## Step 8 — First Trade Entry

After everything is running, test a trade:
```
/trade buy NVDA 5 208.50
```

Bot should:
1. Check compliance (NVDA is clear)
2. Log the trade
3. Update holdings
4. Lock NVDA for 30 days
5. Show you the portfolio impact

---

## Daily Usage

```
Morning:      Bot sends briefing at 8 AM automatically
Trade entry:  /trade buy TICKER SHARES PRICE
Check status: /portfolio
Rebalancing:  /rebalance
Goal check:   /goal
Compliance:   /clearance TICKER
Research:     /stock TICKER
```

---

## Troubleshooting

**Bot not responding:**
- Check TELEGRAM_TOKEN is correct
- Check bot is running (Railway logs)

**GitHub sync failing:**
- Check GITHUB_TOKEN has write permissions
- Check GITHUB_REPO format: `username/repo`

**Prices not loading:**
- yfinance sometimes rate limits
- Wait 60 seconds and try again
- BRK-B ticker (not BRK.B) for Berkshire

---

## File Structure Reference

```
kiko/
├── main.py              ← Start here
├── requirements.txt     ← Dependencies
├── .env                 ← Your secrets (never commit)
├── .env.example         ← Template
├── config/
│   └── settings.py      ← All constants
├── bot/
│   ├── commands.py      ← All /commands
│   ├── routines.py      ← 5 daily + 1 quarterly schedules
│   ├── prices.py        ← Live price fetching
│   ├── compliance.py    ← 30-day rule checker
│   ├── calculations.py  ← CAGR, allocations
│   ├── signals.py       ← Buy/sell detection
│   ├── github_sync.py   ← Read/write .md files
│   └── ai_chat.py       ← Gemini AI free-form chat
└── data/
    ├── 1_holdings.md
    ├── 2_allocations.md
    ├── 3_buy_limits.md
    ├── 4_sell_rules.md
    ├── 5_thesis.md
    ├── 6_goal_tracker.md
    ├── 7_watchlist.md
    ├── 8_trade_log.md
    └── 9_compliance.md
```
