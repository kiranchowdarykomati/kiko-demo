"""
main.py — KiKo Bot Entry Point
================================
Kiran Komati's personal Telegram portfolio assistant.
Goal: $1,000,000 by December 31, 2035 | Target CAGR: 18.0%

STARTUP SEQUENCE:
  1. Configure Python logging (INFO level to stdout).
  2. Build the Telegram Application with the token from .env.
  3. Register all /command handlers (see bot/commands.py).
  4. Wire up 6 APScheduler cron jobs (see setup_scheduler below).
  5. Set the bot's command list in the Telegram UI (set_commands post_init hook).
  6. Start long-polling for messages.

SCHEDULER (all times US Eastern — America/New_York timezone):
  pre_market          Mon–Fri 08:00  — morning brief
  market_open         Mon–Fri 09:35  — opening movers
  midday              Mon–Fri 12:30  — midday signal scan
  end_of_day          Mon–Fri 16:05  — EOD summary + GitHub sync
  weekly_review       Friday  16:30  — weekly allocation + signal review
  quarterly_sigma_update  1st Jan/Apr/Jul/Oct 09:00 — sigma recalibration

HOW TO RUN:
  python main.py          # foreground
  nohup python main.py &  # background (keep running after terminal closes)
"""

import logging
from telegram import BotCommand
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config.settings import TELEGRAM_TOKEN, SCHEDULE
from bot.commands import (
    cmd_start,
    cmd_portfolio,
    cmd_holdings,
    cmd_rebalance,
    cmd_trade,
    cmd_compliance,
    cmd_clearance,
    cmd_goal,
    cmd_limits,
    cmd_stock,
    cmd_thesis,
    cmd_cash,
    cmd_signals,
    cmd_cagr,
    cmd_privacy,
    cmd_update_sigmas,
    cmd_news,
    cmd_sentiment,
    cmd_chat,
)
from bot.routines import (
    routine_pre_market,
    routine_market_open,
    routine_midday,
    routine_end_of_day,
    routine_weekly,
    routine_quarterly,
)

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# SCHEDULER — 5 Daily + 1 Quarterly Routines
# ─────────────────────────────────────────────────────────────────────────────

def setup_scheduler(app):
    """Wire up all 6 cron jobs using APScheduler's AsyncIOScheduler.

    All jobs run in the America/New_York timezone so daylight saving transitions
    are handled automatically.  The scheduler is started before the bot begins
    polling so that the first scheduled run is never missed.

    Args:
        app: The python-telegram-bot Application instance (not used directly here,
             but passed for consistency if scheduler jobs ever need bot context).

    Returns:
        The started AsyncIOScheduler instance.
    """
    scheduler = AsyncIOScheduler(timezone="America/New_York")

    # Routine 1 — Pre-Market 8:00 AM
    scheduler.add_job(
        routine_pre_market,
        trigger="cron",
        hour=8, minute=0,
        day_of_week="mon-fri",
        id="pre_market"
    )

    # Routine 2 — Market Open 9:35 AM (5 min after open to let prices settle)
    scheduler.add_job(
        routine_market_open,
        trigger="cron",
        hour=9, minute=35,
        day_of_week="mon-fri",
        id="market_open"
    )

    # Routine 3 — Midday 12:30 PM
    scheduler.add_job(
        routine_midday,
        trigger="cron",
        hour=12, minute=30,
        day_of_week="mon-fri",
        id="midday"
    )

    # Routine 4 — End of Day 4:05 PM (5 min after close to capture final prices)
    scheduler.add_job(
        routine_end_of_day,
        trigger="cron",
        hour=16, minute=5,
        day_of_week="mon-fri",
        id="end_of_day"
    )

    # Routine 5 — Weekly Review Friday 4:30 PM
    scheduler.add_job(
        routine_weekly,
        trigger="cron",
        hour=16, minute=30,
        day_of_week="fri",
        id="weekly_review"
    )

    # Routine 6 — Quarterly Sigma Update (1st of Q1/Q2/Q3/Q4 at 9:00 AM)
    # Fires on Jan 1, Apr 1, Jul 1, Oct 1 — before market open
    scheduler.add_job(
        routine_quarterly,
        trigger="cron",
        month="1,4,7,10",  # Jan, Apr, Jul, Oct
        day=1,             # 1st of the month
        hour=9, minute=0,
        id="quarterly_sigma_update"
    )

    scheduler.start()
    logger.info("✅ Scheduler started — 6 routines active")
    return scheduler

# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

async def set_commands(app):
    """Register the bot's command list with Telegram (shown in the / menu).

    Called once at startup via the post_init hook on ApplicationBuilder.
    This populates the Telegram UI's command suggestions so users can tap
    a command instead of typing it.

    Args:
        app: The python-telegram-bot Application instance.
    """
    await app.bot.set_my_commands([
        BotCommand("start",      "KiKo portfolio assistant"),
        BotCommand("portfolio",  "Allocation drift + E/X prices, sorted by gap"),
        BotCommand("holdings",   "Shares, prices, values, G/L%"),
        BotCommand("rebalance",  "What to buy or trim today"),
        BotCommand("trade",      "Log a buy or sell trade"),
        BotCommand("compliance", "Active 30-day restrictions"),
        BotCommand("clearance",  "Check one ticker clearance"),
        BotCommand("goal",       "$1M progress + CAGR"),
        BotCommand("limits",     "Buy/sell limit orders"),
        BotCommand("stock",      "Live price + RSI + MAs"),
        BotCommand("thesis",     "Investment thesis for ticker"),
        BotCommand("cash",       "Current cash balance"),
        BotCommand("signals",    "Buy/sell signal scan across all positions"),
        BotCommand("cagr",       "CAGR tracking + required rate to hit $1M"),
        BotCommand("privacy",    "Hide/show dollar amounts for demo mode"),
        BotCommand("news",       "48h macro news + gold/silver + AI cake"),
        BotCommand("sentiment",  "X sentiment via Grok (48h)"),
    ])


def main():
    """Build, configure, and run the KiKo Telegram bot.

    Registers all command handlers, starts the APScheduler cron jobs,
    then enters python-telegram-bot's polling loop.  drop_pending_updates=True
    ensures that any /commands sent while the bot was offline are ignored on
    startup (avoids replaying stale commands with outdated data).
    """
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).post_init(set_commands).build()

    # Register all /command → handler mappings
    app.add_handler(CommandHandler("start",         cmd_start))
    app.add_handler(CommandHandler("portfolio",     cmd_portfolio))
    app.add_handler(CommandHandler("holdings",      cmd_holdings))
    app.add_handler(CommandHandler("rebalance",     cmd_rebalance))
    app.add_handler(CommandHandler("trade",         cmd_trade))
    app.add_handler(CommandHandler("compliance",    cmd_compliance))
    app.add_handler(CommandHandler("clearance",     cmd_clearance))
    app.add_handler(CommandHandler("goal",          cmd_goal))
    app.add_handler(CommandHandler("limits",        cmd_limits))
    app.add_handler(CommandHandler("stock",         cmd_stock))
    app.add_handler(CommandHandler("thesis",        cmd_thesis))
    app.add_handler(CommandHandler("cash",          cmd_cash))
    app.add_handler(CommandHandler("signals",       cmd_signals))
    app.add_handler(CommandHandler("cagr",          cmd_cagr))
    app.add_handler(CommandHandler("privacy",       cmd_privacy))
    app.add_handler(CommandHandler("update_sigmas", cmd_update_sigmas))
    app.add_handler(CommandHandler("news",          cmd_news))
    app.add_handler(CommandHandler("sentiment",     cmd_sentiment))

    # Register free-form chat handler (MessageHandler for non-command text messages)
    # This MUST be added AFTER all CommandHandlers so commands take precedence.
    # Filter: text messages that don't start with "/" (i.e., not commands)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_chat))

    setup_scheduler(app)

    logger.info("🚀 KiKo starting — Kiran Komati's Portfolio Assistant")
    logger.info("Goal: $1,000,000 by Dec 31, 2035")
    logger.info("Required CAGR: 18.0% target | 16.8% floor | 20.0% stretch")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
