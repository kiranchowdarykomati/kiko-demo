# main.py
# KiKo — Entry Point
# $1M by 2035 | Required CAGR: 18.0% target

import logging
from telegram import BotCommand
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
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
    cmd_update_sigmas,
)
from bot.routines import (
    routine_pre_market,
    routine_market_open,
    routine_midday,
    routine_end_of_day,
    routine_weekly,
    routine_quarterly,
)

# ─────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────
# SCHEDULER — 5 Daily + 1 Quarterly Routines
# ─────────────────────────────────────────────────────

def setup_scheduler(app):
    scheduler = AsyncIOScheduler(timezone="America/New_York")

    # Routine 1 — Pre-Market 8:00 AM
    scheduler.add_job(
        routine_pre_market,
        trigger="cron",
        hour=8, minute=0,
        day_of_week="mon-fri",
        id="pre_market"
    )

    # Routine 2 — Market Open 9:35 AM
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

    # Routine 4 — End of Day 4:05 PM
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
    scheduler.add_job(
        routine_quarterly,
        trigger="cron",
        month="1,4,7,10",  # Jan, Apr, Jul, Oct
        day=1,             # 1st of month
        hour=9, minute=0,  # 9:00 AM
        id="quarterly_sigma_update"
    )

    scheduler.start()
    logger.info("✅ Scheduler started — 6 routines active")
    return scheduler

# ─────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────

async def set_commands(app):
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
    ])

def main():
    # Build app
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).post_init(set_commands).build()

    # Register commands
    app.add_handler(CommandHandler("start",      cmd_start))
    app.add_handler(CommandHandler("portfolio",  cmd_portfolio))
    app.add_handler(CommandHandler("holdings",   cmd_holdings))
    app.add_handler(CommandHandler("rebalance",  cmd_rebalance))
    app.add_handler(CommandHandler("trade",      cmd_trade))
    app.add_handler(CommandHandler("compliance", cmd_compliance))
    app.add_handler(CommandHandler("clearance",  cmd_clearance))
    app.add_handler(CommandHandler("goal",       cmd_goal))
    app.add_handler(CommandHandler("limits",     cmd_limits))
    app.add_handler(CommandHandler("stock",      cmd_stock))
    app.add_handler(CommandHandler("thesis",     cmd_thesis))
    app.add_handler(CommandHandler("cash",       cmd_cash))
    app.add_handler(CommandHandler("signals",    cmd_signals))
    app.add_handler(CommandHandler("cagr",       cmd_cagr))
    app.add_handler(CommandHandler("update_sigmas", cmd_update_sigmas))

    # Start scheduler
    setup_scheduler(app)

    # Run bot
    logger.info("🚀 KiKo starting — Kiran Komati's Portfolio Assistant")
    logger.info(f"Goal: $1,000,000 by Dec 31, 2035")
    logger.info(f"Required CAGR: 18.0% target | 16.8% floor | 20.0% stretch")

    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
