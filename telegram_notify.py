# telegram_notify.py
# Handles all Telegram notifications for the trading bot.
# Every other script imports from this file.

import os
import requests
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID")
BASE_URL  = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send(text: str):
    """Send a plain text message to your Telegram bot."""
    try:
        r = requests.post(
            f"{BASE_URL}/sendMessage",
            json={
                "chat_id": CHAT_ID,
                "text": text,
                "parse_mode": "Markdown"
            },
            timeout=10
        )
        r.raise_for_status()
        print(f"Telegram sent OK")
    except Exception as e:
        print(f"Telegram error: {e}")


def send_premarket(date: str, scores: list):
    """Formatted pre-market research message."""
    icons = {"BUY": "🟢", "WATCH": "🟡", "AVOID": "🔴"}
    lines = [
        f"🔍 *PRE-MARKET RESEARCH — {date}*",
        "━━━━━━━━━━━━━━━━━━━━",
        "",
        "*WATCHLIST SCORES*",
        ""
    ]
    for s in scores:
        icon = icons.get(s["score"], "⚪")
        lines.append(f"{icon} *{s['ticker']} — {s['score']}*")
        lines.append(f"  📌 {s['thesis']}")
        if s["score"] != "AVOID":
            lines.append(f"  🎯 Target: ${s['target']} | 🛑 Stop: ${s['stop']}")
        lines.append("")
    lines += [
        "━━━━━━━━━━━━━━━━━━━━",
        "⏰ Execution window opens at 9:35 AM"
    ]
    send("\n".join(lines))


def send_execution(ticker: str, qty: int, price: float,
                   stop: float, target: float):
    """Sent immediately after a trade is placed."""
    send(
        f"⚡ *TRADE EXECUTED*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"✅ *BUY {ticker}*\n"
        f"  Qty: {qty} shares\n"
        f"  Entry: ${price}\n"
        f"  Stop: ${stop}\n"
        f"  Target: ${target}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📂 portfolio-state.md updated\n"
        f"💬 Reply /status for portfolio view"
    )


def send_block(ticker: str, reason: str):
    """Sent when a guardrail blocks an order."""
    send(
        f"🚫 *ORDER BLOCKED*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Ticker: {ticker}\n"
        f"Reason: {reason}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"⚠️ Human review required"
    )


def send_eod(date: str, total: float, cash: float,
             day_pnl: float, day_pct: float, flags: list):
    """End of day summary."""
    pnl_sign = "+" if day_pnl >= 0 else ""
    flags_txt = "\n".join(f"  • {f}" for f in flags) or "  None"
    send(
        f"📊 *END OF DAY — {date}*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💼 Portfolio: ${total:,.2f}\n"
        f"💵 Cash: ${cash:,.2f}\n"
        f"📈 Today: {pnl_sign}${day_pnl:,.2f} ({pnl_sign}{day_pct:.1f}%)\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🔔 Saturday flags:\n{flags_txt}\n"
        f"📂 Full journal in GitHub"
    )


def send_error(routine: str, error: str):
    """Send an error alert if a routine fails."""
    send(
        f"⚠️ *ROUTINE ERROR*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Routine: {routine}\n"
        f"Error: {error}\n"
        f"Check logs immediately."
    )


if __name__ == "__main__":
    send("✅ Telegram connection test successful!")
    print("Test message sent — check your Telegram.")