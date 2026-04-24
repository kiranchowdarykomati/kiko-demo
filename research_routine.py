# research_routine.py
# Runs every weekday at 8:00 AM via Task Scheduler
# 1. Git pull — get latest strategy.md from GitHub
# 2. Yahoo Finance — get real price data for each ticker
# 3. Score each ticker based on momentum and technicals
# 4. Write results to research.md
# 5. Send Telegram message with scores
# 6. Git push — sync research.md back to GitHub

import os
import datetime
import yfinance as yf
from dotenv import load_dotenv
from telegram_notify import send_premarket, send_error
from git_helper import git_pull, git_push

load_dotenv()

STRATEGY_FILE = "strategy.md"
RESEARCH_FILE = "research.md"

# ── Read watchlist from strategy.md ──────────────────────────────────────────

def get_watchlist() -> list:
    """Read watchlist tickers from strategy.md."""
    with open(STRATEGY_FILE, "r") as f:
        for line in f:
            if "NVDA" in line or "AMD" in line:
                tickers = [t.strip() for t in line.split(",")]
                tickers = [t.replace("*", "").strip() for t in tickers]
                tickers = [t for t in tickers if t]
                return tickers
    return ["NVDA", "AMD", "TSM", "MSFT", "GOOGL",
            "META", "AVGO", "AAPL", "AMZN", "PLTR"]

# ── Score a ticker using Yahoo Finance data ───────────────────────────────────

def research_ticker(ticker: str) -> dict:
    """Pull real data from Yahoo Finance and score the ticker."""
    try:
        stock = yf.Ticker(ticker)

        # Get 30 days of price history
        hist = stock.history(period="30d")
        if hist.empty:
            raise ValueError("No price data returned")

        # Current and recent prices
        current_price = round(hist["Close"].iloc[-1], 2)
        price_7d_ago  = round(hist["Close"].iloc[-7], 2)
        price_30d_ago = round(hist["Close"].iloc[0], 2)

        # Price momentum
        momentum_7d  = round((current_price - price_7d_ago) / price_7d_ago * 100, 2)
        momentum_30d = round((current_price - price_30d_ago) / price_30d_ago * 100, 2)

        # Volume trend (today vs 10-day average)
        avg_volume    = hist["Volume"].iloc[-10:].mean()
        latest_volume = hist["Volume"].iloc[-1]
        volume_ratio  = round(latest_volume / avg_volume, 2)

        # Simple moving averages
        sma_10 = round(hist["Close"].iloc[-10:].mean(), 2)
        sma_30 = round(hist["Close"].iloc[-30:].mean(), 2)

        # Get company info
        info = stock.info
        name = info.get("shortName", ticker)

        # ── Scoring logic ─────────────────────────────────────────────────────
        score = "WATCH"  # default

        if (momentum_7d > 2 and
            momentum_30d > 0 and
            current_price > sma_10 and
            sma_10 > sma_30):
            score = "BUY"

        elif (momentum_7d < -3 or
              momentum_30d < -8 or
              current_price < sma_30):
            score = "AVOID"

        # ── Build thesis ──────────────────────────────────────────────────────
        if score == "BUY":
            thesis = (f"Strong momentum: +{momentum_7d}% this week, "
                      f"price above both moving averages")
        elif score == "AVOID":
            thesis = (f"Weak momentum: {momentum_7d}% this week, "
                      f"price below key averages")
        else:
            thesis = (f"Neutral: {momentum_7d}% this week, "
                      f"waiting for clearer direction")

        # ── Calculate target and stop ─────────────────────────────────────────
        stop   = round(current_price * 0.92, 2)   # 8% below current
        target = round(current_price * 1.15, 2)   # 15% above current

        return {
            "ticker":       ticker,
            "name":         name,
            "score":        score,
            "thesis":       thesis,
            "price":        current_price,
            "momentum_7d":  momentum_7d,
            "momentum_30d": momentum_30d,
            "volume_ratio": volume_ratio,
            "sma_10":       sma_10,
            "sma_30":       sma_30,
            "target":       target,
            "stop":         stop,
        }

    except Exception as e:
        print(f"  Error researching {ticker}: {e}")
        return {
            "ticker":       ticker,
            "name":         ticker,
            "score":        "WATCH",
            "thesis":       f"Data error — manual review needed: {e}",
            "price":        0.00,
            "momentum_7d":  0.00,
            "momentum_30d": 0.00,
            "volume_ratio": 0.00,
            "sma_10":       0.00,
            "sma_30":       0.00,
            "target":       0.00,
            "stop":         0.00,
        }

# ── Write results to research.md ─────────────────────────────────────────────

def write_research(scores: list, date: str):
    """Write scored tickers to research.md."""
    buys    = [s for s in scores if s["score"] == "BUY"]
    watches = [s for s in scores if s["score"] == "WATCH"]
    avoids  = [s for s in scores if s["score"] == "AVOID"]

    lines = [
        f"# Pre-Market Research — {date}",
        f"Last updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} by research_routine.py",
        "",
        "## Summary",
        f"- 🟢 BUY: {len(buys)} — {', '.join(s['ticker'] for s in buys) or 'None'}",
        f"- 🟡 WATCH: {len(watches)} — {', '.join(s['ticker'] for s in watches) or 'None'}",
        f"- 🔴 AVOID: {len(avoids)} — {', '.join(s['ticker'] for s in avoids) or 'None'}",
        "",
        "## Watchlist Scores",
        ""
    ]

    for s in scores:
        icon = {"BUY": "🟢", "WATCH": "🟡", "AVOID": "🔴"}.get(s["score"], "⚪")
        lines += [
            f"### {icon} {s['ticker']} — {s['score']}",
            f"- Price:      ${s['price']}",
            f"- 7d momentum: {s['momentum_7d']}%",
            f"- 30d momentum: {s['momentum_30d']}%",
            f"- Volume ratio: {s['volume_ratio']}x avg",
            f"- SMA10: ${s['sma_10']} | SMA30: ${s['sma_30']}",
            f"- Thesis: {s['thesis']}",
        ]
        if s["score"] != "AVOID":
            lines += [
                f"- Target: ${s['target']}",
                f"- Stop:   ${s['stop']}",
            ]
        lines.append("")

    with open(RESEARCH_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"research.md updated — {len(scores)} tickers scored")
    print(f"  BUY: {[s['ticker'] for s in buys]}")
    print(f"  WATCH: {[s['ticker'] for s in watches]}")
    print(f"  AVOID: {[s['ticker'] for s in avoids]}")

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    try:
        date = datetime.date.today().strftime("%a %b %d, %Y")
        print(f"")
        print(f"=== Pre-Market Research — {date} ===")

        # Step 1: Pull latest files from GitHub
        print("Step 1: Git pull...")
        git_pull()

        # Step 2: Read watchlist
        watchlist = get_watchlist()
        print(f"Step 2: Watchlist — {watchlist}")

        # Step 3: Research each ticker
        print("Step 3: Researching tickers via Yahoo Finance...")
        scores = []
        for ticker in watchlist:
            print(f"  Researching {ticker}...")
            result = research_ticker(ticker)
            scores.append(result)
            print(f"  {ticker}: {result['score']} — {result['thesis'][:60]}...")

        # Step 4: Write research.md
        print("Step 4: Writing research.md...")
        write_research(scores, date)

        # Step 5: Send Telegram
        print("Step 5: Sending Telegram...")
        send_premarket(date=date, scores=scores)

        # Step 6: Push to GitHub
        print("Step 6: Git push...")
        git_push(f"research: {date} pre-market scores")

        print(f"=== Research routine complete ===")

    except Exception as e:
        print(f"ERROR: {e}")
        send_error("research_routine", str(e))
        raise

if __name__ == "__main__":
    main()