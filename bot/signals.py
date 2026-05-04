# bot/signals.py
# Buy/sell signal detection across all positions

from datetime import datetime
from bot.prices import get_technicals, get_all_prices, check_limit_alerts
from config.settings import OWNED_TICKERS, OPTIMAL_ALLOCATIONS, SELL_LIMIT_SIGMAS
from bot.calculations import calculate_gbm_limits

def scan_signals(holdings: dict, total_value: float) -> dict:
    """
    Scan all holdings for buy/sell signals.
    Returns categorized signal dict.
    """
    buy_signals = []
    sell_signals = []
    watch_signals = []

    prices = get_all_prices(list(holdings.keys()))
    _, sell_limits = calculate_gbm_limits(prices, {}, SELL_LIMIT_SIGMAS)

    for ticker, data in holdings.items():
        tech = get_technicals(ticker)
        if "error" in tech:
            continue

        price = tech["price"]
        rsi = tech["rsi"]
        above_50ma = tech["above_50ma"]
        above_200ma = tech["above_200ma"]
        trend = tech["trend"]

        current_pct = (data.get("value", 0) / total_value * 100) if total_value > 0 else 0
        target_pct = OPTIMAL_ALLOCATIONS.get(ticker, 0)
        diff = current_pct - target_pct

        signals_triggered = 0
        signal_notes = []

        # ── BUY SIGNALS ──────────────────────────────
        buy_triggers = 0

        if rsi <= 45:
            buy_triggers += 1
            signal_notes.append(f"RSI {rsi} (oversold)")

        if above_200ma and abs(price - tech["ma200"]) / price <= 0.05:
            buy_triggers += 1
            signal_notes.append("Near 200-day MA support")

        if diff < -5:  # Significantly underweight
            buy_triggers += 1
            signal_notes.append(f"Underweight by {abs(diff):.1f}%")

        if trend == "Bullish" and rsi < 60:
            buy_triggers += 1
            signal_notes.append("Bullish trend, not overbought")

        if buy_triggers >= 2 and diff < 0:
            buy_signals.append({
                "ticker": ticker,
                "price": price,
                "rsi": rsi,
                "trend": trend,
                "current_pct": round(current_pct, 1),
                "target_pct": target_pct,
                "diff": round(diff, 1),
                "triggers": buy_triggers,
                "notes": signal_notes
            })

        # ── SELL SIGNALS ─────────────────────────────
        sell_triggers = 0
        sell_notes = []

        if not above_200ma:
            sell_triggers += 1
            sell_notes.append(f"Below 200-day MA (${tech['ma200']})")

        if rsi < 38:
            sell_triggers += 1
            sell_notes.append(f"RSI {rsi} — momentum deteriorating")

        if diff > 5:  # Significantly overweight
            sell_triggers += 1
            sell_notes.append(f"Overweight by {diff:.1f}%")

        if trend == "Bearish":
            sell_triggers += 1
            sell_notes.append("Bearish trend")

        # Sell limit approaching
        if ticker in sell_limits:
            limit = sell_limits[ticker]
            distance = ((limit - price) / price) * 100
            if distance <= 3:
                sell_triggers += 1
                sell_notes.append(f"Near sell limit ${limit}")

        if sell_triggers >= 2:
            sell_signals.append({
                "ticker": ticker,
                "price": price,
                "rsi": rsi,
                "trend": trend,
                "current_pct": round(current_pct, 1),
                "target_pct": target_pct,
                "diff": round(diff, 1),
                "triggers": sell_triggers,
                "notes": sell_notes
            })

        # ── WATCH ────────────────────────────────────
        elif not above_50ma or rsi < 45 or diff > 3:
            watch_signals.append({
                "ticker": ticker,
                "price": price,
                "rsi": rsi,
                "trend": trend,
                "diff": round(diff, 1),
                "note": "Monitor closely"
            })

    # Check limit alerts
    limit_alerts = check_limit_alerts(prices)

    return {
        "buy": buy_signals,
        "sell": sell_signals,
        "watch": watch_signals,
        "limit_alerts": limit_alerts,
        "scan_time": datetime.now().strftime("%b %d %Y %H:%M ET")
    }

def format_signals_message(signals: dict) -> str:
    """Format signals dict into a readable Telegram message."""
    lines = [f"📡 *Signal Scan* — {signals['scan_time']}\n"]

    # Limit alerts first
    if signals["limit_alerts"]:
        lines.append("⚡ *LIMIT ALERTS*")
        for alert in signals["limit_alerts"]:
            lines.append(alert["message"])
        lines.append("")

    # Sell signals
    if signals["sell"]:
        lines.append("🔴 *SELL SIGNALS*")
        for s in signals["sell"]:
            lines.append(
                f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | "
                f"{s['current_pct']}% vs {s['target_pct']}% target\n"
                f"  ↳ {', '.join(s['notes'][:2])}"
            )
        lines.append("")

    # Buy signals
    if signals["buy"]:
        lines.append("🟢 *BUY SIGNALS*")
        for s in signals["buy"]:
            lines.append(
                f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | "
                f"{s['current_pct']}% vs {s['target_pct']}% target\n"
                f"  ↳ {', '.join(s['notes'][:2])}"
            )
        lines.append("")

    # Watch
    if signals["watch"]:
        lines.append("👁 *WATCHING*")
        for s in signals["watch"]:
            lines.append(f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | {s['trend']}")

    if not signals["sell"] and not signals["buy"] and not signals["limit_alerts"]:
        lines.append("✅ No major signals — portfolio looks stable")

    return "\n".join(lines)
