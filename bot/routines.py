# bot/routines.py
# 5 Daily + 1 Quarterly Routines — inspired by Nate Herk framework

from datetime import datetime
from telegram import Bot

from bot.prices import get_all_prices, get_day_change, check_limit_alerts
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

async def send_message(text: str):
    """Send message to your Telegram chat."""
    await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=text,
        parse_mode="Markdown"
    )

# ─────────────────────────────────────────────────────
# ROUTINE 1 — Pre-Market (8:00 AM ET)
# ─────────────────────────────────────────────────────

async def routine_pre_market():
    """
    Morning briefing before market opens.
    - Overnight news context
    - Compliance reminders
    - Limit orders to watch today
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
        progress = goal_progress(total)
        restrictions = get_all_restrictions(TRADE_LOG)
        prices = get_all_prices(
            list(BUY_LIMIT_SIGMAS.keys()) + list(SELL_LIMIT_SIGMAS.keys())
        )
        limit_alerts = check_limit_alerts(prices)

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

        # Today's watchlist
        buy_limits, _ = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS)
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
    """
    Quick check 5 mins after open.
    - Opening moves on key positions
    - Any limits that triggered overnight
    """
    try:
        tickers = [t for t, d in HOLDINGS.items() if d["shares"] > 0]
        prices = get_all_prices(tickers)

        movers = []
        for ticker in tickers:
            change = get_day_change(ticker)
            if abs(change.get("change_pct", 0)) >= 2.0:
                movers.append({
                    "ticker": ticker,
                    "price": change.get("price", 0),
                    "change_pct": change.get("change_pct", 0),
                    "emoji": change.get("emoji", "")
                })

        movers.sort(key=lambda x: abs(x["change_pct"]), reverse=True)

        lines = [f"🔔 *Market Open — {datetime.now().strftime('%H:%M ET')}*\n"]

        if movers:
            lines.append("*Notable moves (>2%):*")
            for m in movers[:5]:
                lines.append(
                    f"• {m['emoji']} *{m['ticker']}* "
                    f"${m['price']} ({m['change_pct']:+.2f}%)"
                )
        else:
            lines.append("✅ No major moves at open (all within ±2%)")

        limit_alerts = check_limit_alerts(prices)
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
    """
    Midday signal scan.
    - Check for any emerging sell signals
    - Flag if anything needs attention before close
    """
    try:
        holdings, _, total = get_portfolio_totals()
        signals = scan_signals(holdings, total)

        if signals["sell"] or signals["limit_alerts"]:
            msg = f"⚠️ *Midday Alert — {datetime.now().strftime('%H:%M ET')}*\n\n"
            msg += format_signals_message(signals)
            await send_message(msg)
        else:
            await send_message(
                f"✅ *Midday Check — {datetime.now().strftime('%H:%M ET')}*\n"
                f"No urgent signals. Portfolio stable."
            )

    except Exception as e:
        await send_message(f"⚠️ Midday routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 4 — End of Day (4:05 PM ET)
# ─────────────────────────────────────────────────────

async def routine_end_of_day():
    """
    Daily close summary.
    - P&L for the day
    - Top movers
    - Push updated holdings to GitHub
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
        progress = goal_progress(total)

        # Day changes
        tickers = [t for t, d in HOLDINGS.items() if d["shares"] > 0]
        day_changes = []
        for ticker in tickers:
            change = get_day_change(ticker)
            if change.get("change_pct"):
                day_changes.append({
                    "ticker": ticker,
                    "change_pct": change["change_pct"],
                    "emoji": change.get("emoji", "")
                })

        day_changes.sort(key=lambda x: x["change_pct"], reverse=True)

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

        # Update holdings.md with latest prices
        # (In production this would rebuild the full .md content)
        write_file(
            "holdings",
            read_file("holdings"),
            f"EOD sync {datetime.now().strftime('%b %d %Y')}"
        )

    except Exception as e:
        await send_message(f"⚠️ EOD routine error: {str(e)}")


# ─────────────────────────────────────────────────────
# ROUTINE 5 — Weekly Review (Friday 4:30 PM ET)
# ─────────────────────────────────────────────────────

async def routine_weekly():
    """
    Friday weekly review.
    - Full signal scan across all positions
    - Allocation drift report
    - CAGR check vs 14.9% target
    - Next week priorities
    """
    try:
        holdings, total_stocks, total = get_portfolio_totals()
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

        holding_prices = {t: d["price"] for t, d in holdings.items() if d["price"] > 0}
        buy_limits, _ = calculate_gbm_limits(holding_prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS)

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
    """
    Quarterly volatility update and portfolio review.
    - Recalculate BUY_LIMIT_SIGMAS from 2-year historical data
    - Update buy limits for changing market conditions
    - Send notification of changes
    """
    try:
        from update_sigmas import update_buy_limit_sigmas
        import importlib
        import config.settings

        # Get current values before update
        old_sigmas = BUY_LIMIT_SIGMAS.copy()

        # Run the sigma update
        update_buy_limit_sigmas()

        # Reload updated settings
        importlib.reload(config.settings)
        from config.settings import BUY_LIMIT_SIGMAS

        # Calculate changes
        changes = []
        for ticker in sorted(BUY_LIMIT_SIGMAS.keys()):
            old_vol = old_sigmas.get(ticker, 0)
            new_vol = BUY_LIMIT_SIGMAS[ticker]
            change_pct = ((new_vol - old_vol) / old_vol * 100) if old_vol > 0 else 0
            if abs(change_pct) > 1:  # Only show meaningful changes
                direction = "↗️" if change_pct > 0 else "↘️" if change_pct < 0 else "➡️"
                changes.append(f"`{ticker}`: {old_vol:.2f} → {new_vol:.2f} {direction} ({change_pct:+.1f}%)")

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
