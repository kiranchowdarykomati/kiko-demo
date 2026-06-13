"""
bot/signals.py — Buy/Sell Signal Detection
==========================================
Scans every active holding against a multi-factor model and classifies each
position as a BUY signal, SELL signal, or WATCH (monitor closely).

SIGNAL LOGIC — multi-factor scoring:
  A position needs 2+ independent triggers to generate a BUY or SELL signal.
  This reduces false positives from single-indicator noise.

  BUY triggers (score +1 each):
    1. RSI ≤ 45            → momentum cooling, potential entry
    2. Near 200-day MA     → price within 5% of the long-term mean (support zone)
    3. Underweight ≥ 5%    → allocation is materially below target, adds urgency
    4. Bullish trend + RSI < 60 → uptrend intact but not overbought

  SELL triggers (score +1 each):
    1. Below 200-day MA    → long-term uptrend broken
    2. RSI < 38            → momentum deteriorating fast
    3. Overweight ≥ 5%     → allocation well above target, trim candidate
    4. Bearish trend       → both MAs declining
    5. Near SELL limit     → GBM model says price is within 3% of the exit target

  WATCH (no buy/sell signal, but bears watching):
    - Below 50MA, or RSI < 45, or overweight ≥ 3%

GBM limits and limit alerts are computed once at the top of scan_signals() and
passed into check_limit_alerts() so GBM math runs exactly once per scan.
"""

from datetime import datetime
from bot.prices import get_technicals, get_all_prices, get_all_ma50s, check_limit_alerts

# Scan timestamps are shown in ET so they align with market-hours context
try:
    from zoneinfo import ZoneInfo as _ZI
    _ET = _ZI("America/New_York")
except Exception:
    import pytz as _pytz
    _ET = _pytz.timezone("America/New_York")
from config.settings import OWNED_TICKERS, OPTIMAL_ALLOCATIONS, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS
from bot.calculations import calculate_gbm_limits


def scan_signals(holdings: dict, total_value: float) -> dict:
    """Scan all active holdings for buy, sell, and watch signals.

    For each holding:
      - Fetches technical indicators (RSI, MAs, trend) via get_technicals().
      - Scores the position against BUY and SELL trigger criteria.
      - Classifies it as buy/sell/watch based on trigger count.
      - Also runs check_limit_alerts() using pre-computed GBM limits.

    Args:
        holdings:    {ticker: {"shares": x, "price": y, "value": z}}
                     as returned by commands.get_portfolio_totals().
        total_value: Total portfolio value (stocks + cash) for allocation math.

    Returns:
        {
            "buy":          list of buy signal dicts,
            "sell":         list of sell signal dicts,
            "watch":        list of watch signal dicts,
            "limit_alerts": list of GBM proximity alerts from check_limit_alerts(),
            "scan_time":    str — formatted timestamp of the scan
        }

        Each signal dict contains:
            ticker, price, rsi, trend, current_pct, target_pct, diff,
            triggers (count), notes (list of trigger descriptions)
    """
    buy_signals   = []
    sell_signals  = []
    watch_signals = []

    prices = get_all_prices(list(holdings.keys()))
    ma50s  = get_all_ma50s(list(holdings.keys()))

    # Compute limits once — both sell signal check and limit alerts use them
    buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)

    for ticker, data in holdings.items():
        tech = get_technicals(ticker)
        if "error" in tech:
            continue

        price       = tech["price"]
        rsi         = tech["rsi"]
        above_50ma  = tech["above_50ma"]
        above_200ma = tech["above_200ma"]
        trend       = tech["trend"]

        current_pct = (data.get("value", 0) / total_value * 100) if total_value > 0 else 0
        target_pct  = OPTIMAL_ALLOCATIONS.get(ticker, 0)
        diff        = current_pct - target_pct

        # ── BUY SIGNALS ──────────────────────────────────────────────────────
        buy_triggers = 0
        signal_notes = []

        if rsi <= 45:
            buy_triggers += 1
            signal_notes.append(f"RSI {rsi} (oversold)")

        if above_200ma and abs(price - tech["ma200"]) / price <= 0.05:
            buy_triggers += 1
            signal_notes.append("Near 200-day MA support")

        if diff < -5:
            buy_triggers += 1
            signal_notes.append(f"Underweight by {abs(diff):.1f}%")

        if trend == "Bullish" and rsi < 60:
            buy_triggers += 1
            signal_notes.append("Bullish trend, not overbought")

        if buy_triggers >= 2 and diff < 0:
            buy_signals.append({
                "ticker":      ticker,
                "price":       price,
                "rsi":         rsi,
                "trend":       trend,
                "current_pct": round(current_pct, 1),
                "target_pct":  target_pct,
                "diff":        round(diff, 1),
                "triggers":    buy_triggers,
                "notes":       signal_notes,
            })

        # ── SELL SIGNALS ─────────────────────────────────────────────────────
        sell_triggers = 0
        sell_notes    = []

        if not above_200ma:
            sell_triggers += 1
            sell_notes.append(f"Below 200-day MA (${tech['ma200']})")

        if rsi < 38:
            sell_triggers += 1
            sell_notes.append(f"RSI {rsi} — momentum deteriorating")

        if diff > 5:
            sell_triggers += 1
            sell_notes.append(f"Overweight by {diff:.1f}%")

        if trend == "Bearish":
            sell_triggers += 1
            sell_notes.append("Bearish trend")

        if ticker in sell_limits:
            limit    = sell_limits[ticker]
            distance = ((limit - price) / price) * 100
            if distance <= 3:
                sell_triggers += 1
                sell_notes.append(f"Near sell limit ${limit}")

        if sell_triggers >= 2:
            sell_signals.append({
                "ticker":      ticker,
                "price":       price,
                "rsi":         rsi,
                "trend":       trend,
                "current_pct": round(current_pct, 1),
                "target_pct":  target_pct,
                "diff":        round(diff, 1),
                "triggers":    sell_triggers,
                "notes":       sell_notes,
            })

        # ── WATCH ────────────────────────────────────────────────────────────
        # Positions that don't qualify for a full signal but warrant close monitoring
        elif not above_50ma or rsi < 45 or diff > 3:
            watch_signals.append({
                "ticker":      ticker,
                "price":       price,
                "rsi":         rsi,
                "trend":       trend,
                "diff":        round(diff, 1),
                "note":        "Monitor closely",
            })

    # Reuse already-computed limits — no redundant GBM calculation
    limit_alerts = check_limit_alerts(prices, buy_limits, sell_limits)

    return {
        "buy":          buy_signals,
        "sell":         sell_signals,
        "watch":        watch_signals,
        "limit_alerts": limit_alerts,
        "scan_time":    datetime.now(tz=_ET).strftime("%b %d %Y %H:%M ET"),
    }


def format_signals_message(signals: dict) -> str:
    """Format a signals dict into a Telegram-ready Markdown message.

    Sections are ordered by urgency: limit alerts → sell signals → buy signals → watch.
    Empty sections are skipped entirely.

    Args:
        signals: Dict returned by scan_signals().

    Returns:
        Multi-line Markdown string suitable for bot.send_message(parse_mode="Markdown").
    """
    lines = [f"📡 *Signal Scan* — {signals['scan_time']}\n"]

    if signals["limit_alerts"]:
        lines.append("⚡ *LIMIT ALERTS*")
        for alert in signals["limit_alerts"]:
            lines.append(alert["message"])
        lines.append("")

    if signals["sell"]:
        lines.append("🔴 *SELL SIGNALS*")
        for s in signals["sell"]:
            lines.append(
                f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | "
                f"{s['current_pct']}% vs {s['target_pct']}% target\n"
                f"  ↳ {', '.join(s['notes'][:2])}"
            )
        lines.append("")

    if signals["buy"]:
        lines.append("🟢 *BUY SIGNALS*")
        for s in signals["buy"]:
            lines.append(
                f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | "
                f"{s['current_pct']}% vs {s['target_pct']}% target\n"
                f"  ↳ {', '.join(s['notes'][:2])}"
            )
        lines.append("")

    if signals["watch"]:
        lines.append("👁 *WATCHING*")
        for s in signals["watch"]:
            lines.append(f"• *{s['ticker']}* ${s['price']} | RSI {s['rsi']} | {s['trend']}")

    if not signals["sell"] and not signals["buy"] and not signals["limit_alerts"]:
        lines.append("✅ No major signals — portfolio looks stable")

    return "\n".join(lines)
