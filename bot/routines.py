"""
bot/routines.py — Scheduled Routines
======================================
Six automated routines fire on a cron schedule managed by APScheduler in main.py.
All routines are async functions that send Telegram messages to TELEGRAM_CHAT_ID.

SCHEDULE (all times US Eastern):
  Routine 1 — Pre-Market      Mon–Fri 08:00  Morning brief: limits, compliance, goal
  Routine 2 — Market Open     Mon–Fri 09:35  Notable movers in the first 5 minutes
  Routine 3 — Midday Scan     Mon–Fri 12:30  Signal scan; alert only if actionable
  Routine 4 — End of Day      Mon–Fri 16:05  P&L summary + GitHub sync
  Routine 5 — Weekly Review   Friday  16:30  Full allocation + signal + priorities
  Routine 6 — Quarterly Sigma 1st Jan/Apr/Jul/Oct 09:00  Volatility recalibration

DESIGN PRINCIPLES:
  - Each routine is fully self-contained: it fetches the data it needs, builds the
    message, and sends it.  No shared state between routines.
  - GBM limits and limit alerts are computed once per routine call and reused
    within that call to avoid redundant yfinance round-trips.
  - The _collect_day_changes() helper deduplicates the per-ticker day-change loop
    used by both routine_market_open and routine_end_of_day.
  - All errors are caught and forwarded to Telegram so a crash in one routine
    doesn't silently fail — the user always knows something went wrong.
"""

from datetime import datetime
from telegram import Bot

# Always display times in US Eastern regardless of the server's local timezone.
# pytz is guaranteed to be installed because APScheduler depends on it.
try:
    from zoneinfo import ZoneInfo as _ZI
    _ET = _ZI("America/New_York")
except Exception:
    import pytz as _pytz
    _ET = _pytz.timezone("America/New_York")

def _now_et() -> datetime:
    """Return the current datetime in US Eastern time (ET/EDT auto-adjusted)."""
    return datetime.now(tz=_ET)

from bot.prices import get_all_prices, get_all_ma50s, get_day_change, check_limit_alerts
from bot.signals import scan_signals, format_signals_message
from bot.calculations import goal_progress, calculate_allocations, calculate_gbm_limits
from bot.compliance import get_all_restrictions
from bot.github_sync import write_file, read_file
from bot.commands import HOLDINGS, CASH, TRADE_LOG, get_portfolio_totals
from config.settings import (
    TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, OWNED_TICKERS,
    REQUIRED_CAGR, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS
)

bot = Bot(token=TELEGRAM_TOKEN)

def _collect_day_changes(tickers: list) -> list:
    """Fetch and collect today's price change for a list of tickers.

    Calls get_day_change() once per ticker (each is a separate yfinance "2d" call
    because we need yesterday's close as the baseline).  Results are sorted
    best-to-worst so callers can slice [:N] for top movers or [-N:] for laggards.

    Tickers with no change_pct in the response (e.g., market closed, data error)
    are excluded from the result.

    Args:
        tickers: List of active portfolio ticker symbols.

    Returns:
        List of dicts sorted by change_pct descending:
        [{"ticker": str, "price": float, "change_pct": float, "emoji": str}, ...]
    """
    changes = []
    for ticker in tickers:
        ch = get_day_change(ticker)
        if ch.get("change_pct") is not None:
            changes.append({
                "ticker": ticker,
                "price": ch.get("price", 0),
                "change_pct": ch["change_pct"],
                "emoji": ch.get("emoji", ""),
            })
    changes.sort(key=lambda x: x["change_pct"], reverse=True)
    return changes

async def send_message(text: str):
    """Send a Markdown-formatted message to the configured Telegram chat.

    Args:
        text: Markdown string.  Uses Telegram's "Markdown" parse mode (not MarkdownV2).
    """
    await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=text,
        parse_mode="Markdown"
    )

# ─────────────────────────────────────────────────────
# ROUTINE 1 — Pre-Market (8:00 AM ET)
# ─────────────────────────────────────────────────────

async def routine_pre_market():
    """Send the morning briefing before the US market opens (08:00 ET, Mon–Fri).

    Content:
      - Portfolio value and goal progress
      - Active compliance restrictions (if any)
      - ⚡ Limit alerts for tickers within 3% of a GBM buy/sell limit
      - 📋 Today's focus: buy limits for all tickers in BUY_LIMIT_SIGMAS with
        current price and distance

    GBM limits are computed once from the freshly fetched limit-ticker prices and
    passed into check_limit_alerts() to avoid a second calculate_gbm_limits() call.
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
        progress = goal_progress(total)
        restrictions = get_all_restrictions(TRADE_LOG)
        limit_tickers = list(BUY_LIMIT_SIGMAS.keys()) + list(SELL_LIMIT_SIGMAS.keys())
        prices    = get_all_prices(limit_tickers)
        ma50s     = get_all_ma50s(limit_tickers)
        buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)
        limit_alerts = check_limit_alerts(prices, buy_limits, sell_limits)

        lines = [
            f"🌅 *KiKo Morning Brief — {datetime.now().strftime('%a %b %d, %Y')}*\n",
            f"Portfolio: *${total:,.0f}* | Goal: {progress['progress_pct']}% of $1M\n",
        ]

        # Compliance
        if restrictions:
            lines.append("⚠️ *COMPLIANCE RESTRICTIONS*")
            for r in restrictions:
                lines.append(
                    f"• {r['ticker']}: {r['action']} locked until "
                    f"{r['unlock_date']} ({r['days_left']} days)"
                )
            lines.append("")

        # Limit alerts
        if limit_alerts:
            lines.append("⚡ *LIMITS TO WATCH TODAY*")
            for alert in limit_alerts:
                lines.append(f"• {alert['message']}")
            lines.append("")

        # Today's watchlist — reuse already-computed buy_limits
        lines.append("📋 *Today's Focus*")
        for ticker, limit in buy_limits.items():
            price = prices.get(ticker, 0)
            if price > 0:
                dist = ((price - limit) / price) * 100
                lines.append(f"• {ticker}: ${price} (buy limit ${limit}, {dist:+.1f}% away)")

        lines.append("\n_Market opens 9:30 AM ET_")

        await send_message("\n".join(lines))

    except Exception as e:
        await send_message(f"⚠️ Pre-market routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 2 — Market Open (9:35 AM ET)
# ─────────────────────────────────────────────────────

async def routine_market_open():
    """Send an opening snapshot 5 minutes after the US market opens (09:35 ET, Mon–Fri).

    Content:
      - Notable movers: positions with |change_pct| ≥ 2%, sorted by magnitude
      - Quiet open confirmation if all positions are within ±2%
      - Limit alerts if any price is within 3% of a GBM limit

    Uses _collect_day_changes() to build the movers list in one pass,
    then re-uses pre-computed GBM limits for the limit alert check.
    """
    try:
        tickers = [t for t, d in HOLDINGS.items() if d["shares"] > 0]
        prices  = get_all_prices(tickers)
        ma50s   = get_all_ma50s(tickers)
        buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)

        all_changes = _collect_day_changes(tickers)
        movers = [m for m in all_changes if abs(m["change_pct"]) >= 2.0]
        movers.sort(key=lambda x: abs(x["change_pct"]), reverse=True)

        lines = [f"🔔 *Market Open — {_now_et().strftime('%H:%M ET')}*\n"]

        if movers:
            lines.append("*Notable moves (>2%):*")
            for m in movers[:5]:
                lines.append(
                    f"• {m['emoji']} *{m['ticker']}* "
                    f"${m['price']} ({m['change_pct']:+.2f}%)"
                )
        else:
            lines.append("✅ No major moves at open (all within ±2%)")

        limit_alerts = check_limit_alerts(prices, buy_limits, sell_limits)
        if limit_alerts:
            lines.append("\n⚡ *Limit alerts:*")
            for alert in limit_alerts:
                lines.append(f"• {alert['message']}")

        await send_message("\n".join(lines))

    except Exception as e:
        await send_message(f"⚠️ Market open routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 3 — Midday Scan (12:30 PM ET)
# ─────────────────────────────────────────────────────

async def routine_midday():
    """Run a midday signal scan and alert only if actionable (12:30 ET, Mon–Fri).

    Calls scan_signals() across all active holdings.  Sends an alert message only
    if there are sell signals or limit alerts — silently confirms "all clear" otherwise.
    This avoids notification fatigue while ensuring urgent signals surface mid-session.
    """
    try:
        holdings, _, total = get_portfolio_totals()
        signals = scan_signals(holdings, total)

        if signals["sell"] or signals["limit_alerts"]:
            msg = f"⚠️ *Midday Alert — {_now_et().strftime('%H:%M ET')}*\n\n"
            msg += format_signals_message(signals)
            await send_message(msg)
        else:
            await send_message(
                f"✅ *Midday Check — {_now_et().strftime('%H:%M ET')}*\n"
                f"No urgent signals. Portfolio stable."
            )

    except Exception as e:
        await send_message(f"⚠️ Midday routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 4 — End of Day (4:05 PM ET)
# ─────────────────────────────────────────────────────

async def routine_end_of_day():
    """Send the end-of-day summary and trigger a GitHub file sync (16:05 ET, Mon–Fri).

    Content:
      - Portfolio total and goal progress
      - Top 3 gainers for the day
      - Bottom 2 laggards for the day
      - GitHub sync: touches holdings.md to record the EOD state

    Uses _collect_day_changes() (same helper as routine_market_open) to build the
    sorted change list.  Top movers = first 3 items (best gains); laggards = last 2
    (worst losses) after sorting ascending.
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
        progress = goal_progress(total)

        tickers = [t for t, d in HOLDINGS.items() if d["shares"] > 0]
        day_changes = _collect_day_changes(tickers)

        lines = [
            f"📊 *EOD Summary — {datetime.now().strftime('%b %d, %Y')}*\n",
            f"Portfolio: *${total:,.0f}*",
            f"Goal progress: {progress['progress_pct']}% of $1M\n",
            "*Top movers today:*",
        ]

        for m in day_changes[:3]:
            lines.append(f"• {m['emoji']} {m['ticker']}: {m['change_pct']:+.2f}%")

        worst = sorted(day_changes, key=lambda x: x["change_pct"])[:2]
        if worst:
            lines.append("\n*Laggards:*")
            for m in worst:
                lines.append(f"• {m['emoji']} {m['ticker']}: {m['change_pct']:+.2f}%")

        lines.append("\n_GitHub sync: updating .md files..._")
        await send_message("\n".join(lines))

        # Rebuild holdings.md with current live prices
        now_str = datetime.now().strftime("%b %d, %Y")
        md_lines = [
            f"# Holdings — {now_str}\n",
            f"**Portfolio Total:** ${total:,.0f} | **Stocks:** ${total_stocks:,.0f} | **Cash:** ${CASH:,.0f}\n",
            "| Ticker | Shares | Price | Value | Avg Cost | G/L% |",
            "|--------|--------|-------|-------|----------|------|",
        ]
        for ticker, data in sorted(holdings.items(), key=lambda x: x[1]["value"], reverse=True):
            if data["shares"] == 0:
                continue
            avg_cost = HOLDINGS.get(ticker, {}).get("avg_cost", 0)
            price    = data["price"]
            shares   = data["shares"]
            val      = data["value"]
            if avg_cost > 0 and price > 0:
                gl_pct = ((price - avg_cost) / avg_cost) * 100
                gl_str = f"{gl_pct:+.1f}%"
            else:
                gl_str = "—"
            md_lines.append(
                f"| {ticker} | {shares:.4f} | ${price:,.2f} | ${val:,.2f} | ${avg_cost:,.2f} | {gl_str} |"
            )

        write_file(
            "holdings",
            "\n".join(md_lines),
            f"EOD sync {datetime.now().strftime('%b %d %Y')}"
        )

    except Exception as e:
        await send_message(f"⚠️ EOD routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 5 — Weekly Review (Friday 4:30 PM ET)
# ─────────────────────────────────────────────────────

async def routine_weekly():
    """Send a comprehensive weekly review after Friday's close (16:30 ET, Fridays).

    Content:
      - Portfolio value and goal on-track status
      - Allocation gaps: positions to trim and positions to add
      - Signal summary: count of sell / buy / watch signals
      - Next week priorities: top 3 underweight positions with buy limits

    GBM limits are computed once at the top from enriched holdings prices and
    reused for the "Next Week Priorities" section, avoiding a redundant calculation.
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
        holding_prices = {t: d["price"] for t, d in holdings.items() if d["price"] > 0}
        ma50s = get_all_ma50s(list(holding_prices.keys()))
        buy_limits, _ = calculate_gbm_limits(holding_prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)
        allocs = calculate_allocations(holdings, total)
        progress = goal_progress(total)
        signals = scan_signals(holdings, total)

        overweight = [(t, d) for t, d in allocs.items() if d["diff"] > 5]
        underweight = [(t, d) for t, d in allocs.items() if d["diff"] < -3]

        lines = [
            f"📅 *Weekly Review — {datetime.now().strftime('%b %d, %Y')}*\n",
            f"Portfolio: *${total:,.0f}*",
            f"Goal: {progress['progress_pct']}% of $1M",
            f"Status: {'🟢 ON TRACK' if progress['on_track'] else '🔴 NEEDS ATTENTION'}\n",
            f"*Allocation Gaps:*",
        ]

        if overweight:
            lines.append("Trim:")
            for t, d in overweight:
                lines.append(f"  • {t}: {d['current_pct']}% vs {d['target_pct']}% target")

        if underweight:
            lines.append("Add:")
            for t, d in underweight:
                lines.append(f"  • {t}: {d['current_pct']}% vs {d['target_pct']}% target")

        lines.append(f"\n*Signal Summary:*")
        lines.append(f"🔴 Sell signals: {len(signals['sell'])}")
        lines.append(f"🟢 Buy signals: {len(signals['buy'])}")
        lines.append(f"👁 Watching: {len(signals['watch'])}")

        lines.append(f"\n*Next Week Priorities:*")
        if underweight:
            top_underweight = sorted(underweight, key=lambda x: x[1]["diff"])[:3]
            for t, d in top_underweight:
                limit = buy_limits.get(t, "market")
                lines.append(f"  1. Add {t} (target ${limit})")

        lines.append(f"\n_Full signal scan: /signals_")
        lines.append(f"_Rebalancing plan: /rebalance_")

        await send_message("\n".join(lines))

    except Exception as e:
        await send_message(f"⚠️ Weekly review error: {str(e)}")

# ─────────────────────────────────────────────────────
# ROUTINE 6 — Quarterly Sigma Update (1st Monday of Q1/Q2/Q3/Q4)
# ─────────────────────────────────────────────────────

async def routine_quarterly():
    """Recalculate BUY_LIMIT_SIGMAS from 2-year historical data (1st of Jan/Apr/Jul/Oct).

    Steps:
      1. Calls update_buy_limit_sigmas() which fetches 2 years of price history,
         computes annualized volatility for each ticker, and rewrites settings.py.
         Returns (old_sigmas, new_volatilities) for change comparison.
      2. Reloads config.settings via importlib so the updated values are live.
      3. Calls format_sigma_changes() to get a human-readable diff list.
      4. Sends a Telegram message summarizing what changed.

    The quarterly cadence ensures limits stay calibrated as market volatility regimes
    shift (e.g., a bull market will lower implied vols, tightening the limits).
    """
    try:
        from update_sigmas import update_buy_limit_sigmas, format_sigma_changes
        import importlib
        import config.settings

        # Run the sigma update — returns (old_sigmas, new_volatilities)
        old_sigmas, new_vols = update_buy_limit_sigmas()

        # Reload updated settings
        importlib.reload(config.settings)

        changes = format_sigma_changes(old_sigmas, new_vols) if new_vols else []

        # Send notification
        quarter_names = {1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4"}
        current_quarter = (datetime.now().month - 1) // 3 + 1
        quarter_name = quarter_names.get(current_quarter, "Q?")

        lines = [
            f"📊 *Quarterly Sigma Update — {quarter_name} {datetime.now().year}*\n",
            f"✅ BUY_LIMIT_SIGMAS recalculated from 2-year historical data\n",
        ]

        if changes:
            lines.append("*Significant Changes:*")
            lines.extend(changes[:10])  # Limit to top 10 changes
            if len(changes) > 10:
                lines.append(f"_... and {len(changes) - 10} more_")
        else:
            lines.append("*No significant volatility changes detected*")

        lines.append(f"\n*New Buy Limits:* /limits")
        lines.append(f"*Portfolio Check:* /portfolio")

        await send_message("\n".join(lines))

    except Exception as e:
        await send_message(f"⚠️ Quarterly sigma update error: {str(e)}")
