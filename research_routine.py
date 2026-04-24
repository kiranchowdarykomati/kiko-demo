# research_routine.py
# Runs every weekday at 8:00 AM via Task Scheduler
# 1. Git pull — get latest strategy.md from GitHub
# 2. Call Gemini API — score each ticker
# 3. Write results to research.md
# 4. Send Telegram message with scores
# 5. Git push — sync research.md back to GitHub

import os
import json
import datetime
import google.generativeai as genai
from dotenv import load_dotenv
from telegram_notify import send_premarket, send_error
from git_helper import git_pull, git_push

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-2.0-flash")

STRATEGY_FILE = "strategy.md"
RESEARCH_FILE = "research.md"

# ── Read watchlist from strategy.md ──────────────────────────────────────────

def get_watchlist() -> list:
    """Read watchlist tickers from strategy.md."""
    with open(STRATEGY_FILE, "r") as f:
        for line in f:
            # Find the line with tickers
            if "NVDA" in line or "AMD" in line:
                tickers = [t.strip() for t in line.split(",")]
                # Clean up any markdown formatting
                tickers = [t.replace("*", "").strip() for t in tickers]
                tickers = [t for t in tickers if t]  # remove empty strings
                return tickers
    # Fallback if not found
    return ["NVDA", "AMD", "TSMC", "MSFT", "GOOGL",
            "META", "AVGO", "AAPL", "AMZN", "PLTR"]

# ── Call Gemini API ───────────────────────────────────────────────────────────

def research_ticker(ticker: str) -> dict:
    """Call Gemini to research a single ticker."""
    prompt = f"""
You are a pre-market research analyst. Today is {datetime.date.today()}.

Research the stock ticker: {ticker}

Based on recent market knowledge provide:
1. A score: BUY, WATCH, or AVOID
2. One sentence thesis explaining why
3. A realistic entry target price
4. A stop loss price (max 8% below entry)

Respond ONLY with valid JSON in this exact format, no markdown, no explanation:
{{
  "ticker": "{ticker}",
  "score": "BUY",
  "thesis": "one sentence explanation here",
  "target": 0.00,
  "stop": 0.00
}}
"""
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        # Clean up in case Gemini adds backticks
        text = text.replace("```json", "").replace("```", "").strip()
        data = json.loads(text)
        return data
    except Exception as e:
        print(f"  Error researching {ticker}: {e}")
        return {
            "ticker": ticker,
            "score": "WATCH",
            "thesis": "Could not retrieve data — manual review needed",
            "target": 0.00,
            "stop": 0.00
        }

# ── Write results to research.md ─────────────────────────────────────────────

def write_research(scores: list, date: str):
    """Write scored tickers to research.md."""
    lines = [
        f"# Pre-Market Research — {date}",
        f"Last updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} by research_routine.py",
        "",
        "## Summary",
        f"- BUY: {sum(1 for s in scores if s['score'] == 'BUY')}",
        f"- WATCH: {sum(1 for s in scores if s['score'] == 'WATCH')}",
        f"- AVOID: {sum(1 for s in scores if s['score'] == 'AVOID')}",
        "",
        "## Watchlist Scores",
        ""
    ]
    for s in scores:
        lines.append(f"### {s['ticker']} — {s['score']}")
        lines.append(f"- Thesis: {s['thesis']}")
        if s["score"] != "AVOID":
            lines.append(f"- Target: ${s['target']}")
            lines.append(f"- Stop: ${s['stop']}")
        lines.append("")

    with open(RESEARCH_FILE, "w") as f:
        f.write("\n".join(lines))

    print(f"research.md updated — {len(scores)} tickers scored")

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
        print("Step 3: Researching tickers...")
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