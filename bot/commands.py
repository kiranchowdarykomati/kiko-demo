"""
bot/commands.py — Telegram Command Handlers
=============================================
Every /command the user can send to KiKo is implemented here as an async
handler function following the python-telegram-bot v20 pattern:
    async def cmd_X(update: Update, context: ContextTypes.DEFAULT_TYPE)

HOLDINGS STATE:
  HOLDINGS and CASH are module-level dicts that persist for the lifetime of the
  bot process.  They are initialized at import time from holdings.json on GitHub;
  if GitHub is unavailable the _DEFAULT_HOLDINGS dict is used as a fallback.
  Every /trade call mutates HOLDINGS and CASH in memory and then writes the
  updated state back to GitHub via write_json().

HELPER FUNCTIONS:
  enrich_holdings()    — adds live prices and computed values to HOLDINGS
  get_portfolio_totals() — returns (holdings, stock_total, total_with_cash)

PRICE EFFICIENCY:
  Commands that need prices call get_portfolio_totals() (which calls get_all_prices()
  internally).  The 60-second cache in prices.py means that two commands fired in
  rapid succession share the same yfinance data.
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from telegram import Update
from telegram.ext import ContextTypes

from bot.prices import get_all_prices, get_all_ma50s, get_technicals, get_day_change, get_analyst_targets
from bot.signals import scan_signals, format_signals_message
from bot.compliance import check_clearance, get_all_restrictions, get_unlock_date, is_etf
from bot.calculations import (
    calculate_allocations, calculate_gbm_limits, goal_progress,
    project_portfolio, remaining_contributions, calculate_cagr,
    calculate_required_cagr, get_tiered_projections
)
from bot.github_sync import (
    read_file, write_file, append_to_trade_log, update_compliance,
    read_json, write_json, load_trade_log
)
from bot.ai_chat import chat_with_gemini, fetch_financial_news, fetch_x_sentiment
from config.settings import (
    OWNED_TICKERS, OPTIMAL_ALLOCATIONS, BUY_LIMIT_SIGMAS,
    SELL_LIMIT_SIGMAS, TIERS, TIER_NAMES, GOAL_AMOUNT,
    REQUIRED_CAGR, CAGR_FLOOR, CAGR_TARGET, CAGR_STRETCH,
    BASELINE_VALUE, CONTRIBUTION_START
)

# ─────────────────────────────────────────────────────
# HOLDINGS STATE (loaded from GitHub at startup, with fallback defaults)
# ─────────────────────────────────────────────────────

# Fallback defaults if GitHub not configured
_DEFAULT_HOLDINGS = {
    "MSFT":  {"shares": 40.000,  "avg_cost": 400.00},
    "GOOGL": {"shares": 35.000,  "avg_cost": 180.00},
    "NVDA":  {"shares": 25.000,  "avg_cost": 200.00},
    "AMZN":  {"shares": 20.000,  "avg_cost": 220.00},
    "ASML":  {"shares": 6.000,   "avg_cost": 900.00},
    "TSM":   {"shares": 20.000,  "avg_cost": 350.00},
    "ISRG":  {"shares": 8.000,   "avg_cost": 500.00},
    "VRT":   {"shares": 12.000,  "avg_cost": 300.00},
    "CRWD":  {"shares": 5.000,   "avg_cost": 500.00},
    "MRVL":  {"shares": 25.000,  "avg_cost": 80.00},
    "CVX":   {"shares": 15.000,  "avg_cost": 160.00},
    "BRK-B": {"shares": 6.000,   "avg_cost": 500.00},
    "MPLX":  {"shares": 30.000,  "avg_cost": 50.00},
    "SIVR":  {"shares": 0.000,   "avg_cost": 0.00},
    "EME":   {"shares": 0.000,   "avg_cost": 0.00},
    "GLD":   {"shares": 0.000,   "avg_cost": 0.00},
}

# Try to load from GitHub; fall back to defaults if GitHub fails or is not configured
_state = read_json("holdings")
HOLDINGS = _state.get("positions", _DEFAULT_HOLDINGS) if _state else _DEFAULT_HOLDINGS
CASH = float(_state.get("cash", 10000.0)) if _state else 10000.0

_tl = load_trade_log()
TRADE_LOG = _tl if _tl is not None else []

# ─────────────────────────────────────────────────────
# PRIVACY MODE
# When True, all dollar amounts and share counts in command replies
# are replaced with "***" so you can demo the bot without revealing
# actual portfolio values.  Toggle with /privacy.
# ─────────────────────────────────────────────────────

_privacy_mode: bool = False

def _mv(value: float, fmt: str = ",.0f") -> str:
    """Return a formatted number, or '＊＊＊' when privacy mode is active.

    Uses Unicode full-width asterisks (U+FF0A) rather than ASCII '*' so the
    masked value never triggers Telegram's Markdown bold/italic parser.
    """
    return "＊＊＊" if _privacy_mode else format(value, fmt)

def _mv_b(value: float, fmt: str = ",.0f") -> str:
    """Like _mv() but Markdown-bolds the dollar value when not in privacy mode."""
    return "$＊＊＊" if _privacy_mode else f"*${format(value, fmt)}*"

# ─────────────────────────────────────────────────────
# HELPER: Enrich holdings with live prices
# ─────────────────────────────────────────────────────

def enrich_holdings():
    """Attach live prices and computed dollar values to each holding.

    Fetches current prices for all positions with shares > 0 via get_all_prices()
    (which uses the 60-second cache in prices.py).  Positions with zero shares
    (e.g., EME, GLD while being built up) are included in the returned dict
    with price=0 and value=0 so allocation math still accounts for them.

    Returns:
        (enriched, total_stocks) where:
          enriched      — {ticker: {"shares": float, "price": float, "value": float}}
          total_stocks  — sum of all position values in USD
    """
    tickers = [t for t, d in HOLDINGS.items() if d["shares"] > 0]
    prices = get_all_prices(tickers)
    enriched = {}
    total = 0

    for ticker, data in HOLDINGS.items():
        shares = data["shares"]
        price = prices.get(ticker, 0)
        value = round(shares * price, 2)
        enriched[ticker] = {
            "shares": shares,
            "price": price,
            "value": value,
        }
        total += value

    return enriched, round(total, 2)

def get_portfolio_totals():
    """Return enriched holdings and portfolio value totals.

    Convenience wrapper used by every command and routine that needs portfolio data.
    Calling this once per request is sufficient — the price cache prevents
    redundant yfinance hits within the same 60-second window.

    Returns:
        (holdings, total_stocks, total_with_cash) where:
          holdings         — {ticker: {"shares", "price", "value"}} with live prices
          total_stocks     — sum of stock position values in USD
          total_with_cash  — total_stocks + CASH
    """
    holdings, total_stocks = enrich_holdings()
    return holdings, total_stocks, total_stocks + CASH

# ─────────────────────────────────────────────────────
# /start
# ─────────────────────────────────────────────────────

def _get_build_id() -> str:
    """Return short git commit hash for deploy verification."""
    try:
        root = Path(__file__).resolve().parent.parent
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=3, cwd=root,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:
        pass
    return "unknown"


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the welcome message with a full command reference.

    Triggered by /start.  Shows every available command grouped by category.
    """
    msg = (
        "👋 *Hi, I'm KiKo!*\n"
        "_Your personal portfolio assistant_\n"
        "_$1,000,000 by December 31, 2035_\n\n"
        "Available commands:\n\n"
        "📊 *Portfolio*\n"
        "/portfolio — Allocation drift + E/X prices (sorted by gap)\n"
        "/holdings — Shares, prices, values, G/L%\n"
        "/rebalance — What to do today\n"
        "/cash — Cash position (add/set subcommands)\n\n"
        "📈 *Trading*\n"
        "/trade buy NVDA 10 208.50\n"
        "/trade sell TSM 26 388.00\n"
        "/limits — All buy/sell limits\n"
        "/signals — Buy/sell signals\n\n"
        "🎯 *Goal*\n"
        "/goal — $1M progress\n"
        "/cagr — CAGR tracking\n\n"
        "🔒 *Compliance*\n"
        "/compliance — Active restrictions\n"
        "/clearance NVDA — Check one ticker\n\n"
        "📚 *Research*\n"
        "/thesis NVDA — Why I own it\n"
        "/stock NVDA — Price + technicals\n\n"
        "🤖 *AI Insights*\n"
        "/news — Macro news brief (48h, gold/silver + AI cake)\n"
        "/sentiment — X sentiment via Grok (optional: /sentiment NVDA)\n"
        "_Just type a question (no / needed)_\n"
        "Ask me: 'Should I buy more NVDA?' or 'Is CRWD underweight?'\n"
        "I'll analyze with full portfolio context.\n\n"
        "🔒 *Privacy*\n"
        "/privacy — Hide/show dollar amounts (demo mode)\n\n"
        f"_Build: {_get_build_id()}_"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /portfolio
# ─────────────────────────────────────────────────────

async def cmd_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show the allocation drift view — every position sorted by how far it is from target.

    Displays a code-block table with columns:
        Tkr   Cur%  Tgt%  Dif%  Action   E/X
    Sorted by |Dif%| descending so the positions needing most attention appear first.

    Action codes:
        🔴A = Add urgently (>5% underweight)   🟡A = Add (2-5% underweight)
        ✅H = Hold (within ±2%)                ⚠T  = Trim (2-5% overweight)
        🔴T = Trim urgently (>5% overweight)

    E/X column shows the GBM-derived entry price (buy limit) for Add actions
    and exit price (sell limit) for Trim actions.

    Triggered by /portfolio.
    """
    await update.message.reply_text("⏳ Fetching live prices...")

    holdings, total_stocks, total = get_portfolio_totals()

    holding_prices = {t: d["price"] for t, d in holdings.items() if d["price"] > 0}
    ma50s = get_all_ma50s(list(holding_prices.keys()))
    buy_limits, sell_limits = calculate_gbm_limits(holding_prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)

    # Pre-compute drift for all positions then sort by magnitude — biggest gaps first
    rows = []
    for ticker, data in holdings.items():
        if data["shares"] == 0:
            continue
        pct    = (data["value"] / total * 100) if total > 0 else 0
        target = OPTIMAL_ALLOCATIONS.get(ticker, 0)
        diff   = pct - target
        rows.append((ticker, data, pct, target, diff))
    rows.sort(key=lambda x: -abs(x[4]))

    lines = [
        f"💼 *KiKo Portfolio — {datetime.now().strftime('%b %d, %Y')}*\n",
        f"Total: {_mv_b(total)} | Stocks: ${_mv(total_stocks)} | Cash: ${_mv(CASH)}\n",
        "```",
        f"{'Tkr':<5}  {'Cur%':>5}  {'Tgt%':>5}  {'Dif%':>5}  Action   E/X",
        "─" * 42,
    ]

    for ticker, data, pct, target, diff in rows:
        if diff >= 5:
            action = "🔴T"
            limit  = sell_limits.get(ticker)
            ex_str = f"${limit:,.0f}" if limit else "—"
        elif diff >= 2:
            action = "⚠T"
            limit  = sell_limits.get(ticker)
            ex_str = f"${limit:,.0f}" if limit else "—"
        elif diff <= -5:
            action = "🔴A"
            limit  = buy_limits.get(ticker)
            ex_str = f"${limit:,.0f}" if limit else "—"
        elif diff <= -2:
            action = "🟡A"
            limit  = buy_limits.get(ticker)
            ex_str = f"${limit:,.0f}" if limit else "—"
        else:
            action = "✅H"
            ex_str = "—"

        lines.append(
            f"{ticker:<5}  {pct:>5.1f}  {target:>5.1f}  {diff:>+5.1f}  {action}   {ex_str}"
        )

    lines.append("─" * 42)
    lines.append(f"Stocks: ${_mv(total_stocks)} | Cash: ${_mv(CASH)}")
    lines.append("```")
    lines.append(
        "_✅H=Hold ⚠T=Trim 🔴T=Trim! 🟡A=Add 🔴A=Add!_\n"
        "_Sorted by drift — biggest gaps first_\n"
        "_E/X = Entry (Add) or Exit (Trim) price_"
    )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /holdings
# ─────────────────────────────────────────────────────

async def cmd_holdings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show a holdings snapshot — shares, current price, market value, and unrealized G/L%.

    Displays a code-block table sorted by position value (largest first).
    G/L% is computed against the avg_cost stored in HOLDINGS (from Robinhood cost basis).
    The footer summarizes winner/loser counts and best/worst performers.

    Triggered by /holdings.
    """
    await update.message.reply_text("⏳ Fetching live prices...")

    holdings, total_stocks, total = get_portfolio_totals()

    lines = [
        f"💰 *KiKo Holdings — {datetime.now().strftime('%b %d, %Y')}*\n",
        f"Total: {_mv_b(total)} | Stocks: ${_mv(total_stocks)}\n",
        "```",
        f"{'Tkr':<5}  {'Shs':>5}  {'Price':>5}  {'Val':>5}   G/L%",
        "─" * 36,
    ]

    sorted_holdings = sorted(
        [(t, d) for t, d in holdings.items() if d["shares"] > 0],
        key=lambda x: x[1]["value"],
        reverse=True
    )

    all_gl = []

    for ticker, data in sorted_holdings:
        avg_cost  = HOLDINGS.get(ticker, {}).get("avg_cost", 0)
        price     = data["price"]
        shares    = data["shares"]
        val       = data["value"]

        price_str  = f"{price:,.0f}" if price >= 10 else f"{price:.2f}"
        shares_str = "＊＊＊" if _privacy_mode else f"{shares:.1f}"
        val_str    = "＊＊＊" if _privacy_mode else f"{val / 1000:.1f}k"

        if avg_cost > 0 and price > 0:
            gl_pct  = ((price - avg_cost) / avg_cost) * 100
            gl_icon = "🟢" if gl_pct >= 0 else "🔴"
            gl_str  = f"{gl_icon}{gl_pct:+.1f}%"
            all_gl.append((ticker, gl_pct))
        else:
            gl_str = "—"

        lines.append(
            f"{ticker:<5}  {shares_str:>5}  {price_str:>5}  {val_str:>5}  {gl_str}"
        )

    lines.append("─" * 36)
    lines.append(f"Total: ${_mv(total_stocks)}")
    lines.append("```")

    winners = [(t, p) for t, p in all_gl if p >= 0]
    losers  = [(t, p) for t, p in all_gl if p < 0]
    lines.append(f"\nWinners: {len(winners)} | Losers: {len(losers)}")

    if all_gl:
        best  = max(all_gl, key=lambda x: x[1])
        worst = min(all_gl, key=lambda x: x[1])
        lines.append(
            f"Best: {best[0]} {best[1]:+.1f}% | Worst: {worst[0]} {worst[1]:+.1f}%"
        )

    lines.append("\n_Prices live via yfinance_")
    lines.append("_G/L% based on avg cost from Robinhood_")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /rebalance
# ─────────────────────────────────────────────────────

async def cmd_rebalance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate an actionable rebalancing plan for today.

    Lists positions to TRIM (>5% over target) and positions to ADD (<3% under target),
    annotated with:
      - Dollar amounts needed to reach target
      - GBM buy limit (for Add candidates)
      - Compliance lock status (⛔ LOCKED if within the 30-day window)

    Triggered by /rebalance.
    """
    await update.message.reply_text("⏳ Building rebalancing plan...")

    holdings, _, total = get_portfolio_totals()
    allocs = calculate_allocations(holdings, total)

    holding_prices = {t: d["price"] for t, d in holdings.items() if d["price"] > 0}
    ma50s = get_all_ma50s(list(holding_prices.keys()))
    buy_limits, _ = calculate_gbm_limits(holding_prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)

    restrictions = get_all_restrictions(TRADE_LOG)
    restricted_tickers = [r["ticker"] for r in restrictions]

    sells = [(t, d) for t, d in allocs.items() if d["diff"] > 5]
    buys = [(t, d) for t, d in allocs.items() if d["diff"] < -3]

    lines = [f"⚖️ *Rebalancing Plan — {datetime.now().strftime('%b %d')}*\n"]

    if sells:
        lines.append("*SELL / TRIM:*")
        for ticker, data in sorted(sells, key=lambda x: -x[1]["diff"]):
            locked   = "⛔ LOCKED" if ticker in restricted_tickers else ""
            amt      = _mv(abs(data['dollar_diff']))
            lines.append(
                f"• {ticker}: {data['current_pct']}% → {data['target_pct']}% "
                f"(trim ${amt}) {locked}"
            )

    if buys:
        lines.append("\n*BUY / ADD:*")
        for ticker, data in sorted(buys, key=lambda x: x[1]["diff"]):
            locked = "⛔ LOCKED" if ticker in restricted_tickers else ""
            limit  = buy_limits.get(ticker, "market")
            amt    = _mv(abs(data['dollar_diff']))
            lines.append(
                f"• {ticker}: {data['current_pct']}% → {data['target_pct']}% "
                f"(add ${amt}) @ ${limit} {locked}"
            )

    if restricted_tickers:
        lines.append(f"\n_⛔ Restricted: {', '.join(restricted_tickers)}_")

    lines.append("\n_Use /trade to log each order_")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /trade
# ─────────────────────────────────────────────────────

async def cmd_trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log a buy or sell trade and update all affected state.

    Usage: /trade [buy|sell] [TICKER] [SHARES] [PRICE]
    Example: /trade buy NVDA 10 208.50

    On success:
      1. Checks compliance — blocks the trade if the ticker is within its 30-day window.
      2. Updates HOLDINGS (share count) and CASH in memory.
      3. Appends the trade to TRADE_LOG.
      4. Writes a new row to 8_trade_log.md on GitHub.
      5. Updates 9_compliance.md with the new lockout (non-ETF tickers only).
      6. Persists updated holdings to holdings.json on GitHub.
      7. Replies with a portfolio impact summary.

    Triggered by /trade buy|sell TICKER SHARES PRICE.
    """
    args = context.args

    if len(args) < 4:
        await update.message.reply_text(
            "Usage: /trade [buy|sell] [TICKER] [SHARES] [PRICE]\n"
            "Example: /trade buy NVDA 10 208.50"
        )
        return

    action = args[0].lower()
    ticker = args[1].upper()
    try:
        shares = float(args[2])
        price = float(args[3])
    except ValueError:
        await update.message.reply_text("❌ Invalid shares or price. Use numbers.")
        return

    if action not in ["buy", "sell"]:
        await update.message.reply_text("❌ Action must be 'buy' or 'sell'")
        return

    # Compliance check
    compliance = check_clearance(ticker, TRADE_LOG)
    if not compliance["cleared"]:
        await update.message.reply_text(compliance["message"])
        return

    # Calculate impact
    total_cost = round(shares * price, 2)
    trade_date = datetime.now().strftime("%Y-%m-%d")
    unlock_date = get_unlock_date(trade_date)

    # Update holdings
    if action == "buy":
        HOLDINGS[ticker] = HOLDINGS.get(ticker, {"shares": 0, "avg_cost": 0})
        HOLDINGS[ticker]["shares"] = round(
            HOLDINGS[ticker]["shares"] + shares, 4
        )
        global CASH
        CASH = round(CASH - total_cost, 2)
    else:
        if ticker not in HOLDINGS or HOLDINGS[ticker]["shares"] < shares:
            await update.message.reply_text(
                f"❌ Cannot sell {shares} shares of {ticker} — insufficient position"
            )
            return
        HOLDINGS[ticker]["shares"] = round(
            HOLDINGS[ticker]["shares"] - shares, 4
        )
        CASH = round(CASH + total_cost, 2)

    # Log trade
    trade_entry = {
        "date": trade_date,
        "action": action,
        "ticker": ticker,
        "shares": shares,
        "price": price,
        "total": total_cost
    }
    TRADE_LOG.append(trade_entry)

    # Update .md files
    log_row = (
        f"| {trade_date} | {action.upper()} | {ticker} | "
        f"{shares} | ${price} | ${total_cost:,.2f} | Manual entry |"
    )
    append_to_trade_log(log_row)

    if not is_etf(ticker):
        update_compliance(ticker, action.upper(), trade_date, unlock_date)

    sync_ok = write_json("holdings", {
        "last_updated": trade_date,
        "cash": CASH,
        "positions": {
            t: {"shares": d["shares"], "avg_cost": d["avg_cost"]}
            for t, d in HOLDINGS.items()
        }
    })

    # Get new portfolio value for impact
    holdings, total_stocks, total = get_portfolio_totals()
    new_pct = (holdings[ticker]["value"] / total * 100) if total > 0 else 0
    target_pct = OPTIMAL_ALLOCATIONS.get(ticker, 0)

    etf_note = " _(ETF — no compliance lock)_" if is_etf(ticker) else ""
    sync_note = "" if sync_ok else "\n⚠️ _GitHub sync failed — holdings.json not updated_"

    msg = (
        f"✅ *Trade Logged*\n\n"
        f"Action: *{action.upper()} {ticker}*\n"
        f"Shares: {_mv(shares, '.4g')}\n"
        f"Price: ${price:,.2f}\n"
        f"Total: ${_mv(total_cost, ',.2f')}\n\n"
        f"*Portfolio Impact:*\n"
        f"{ticker}: {new_pct:.1f}% (target: {target_pct}%)\n"
        f"Cash: ${_mv(CASH, ',.2f')}\n\n"
        f"*Compliance:*\n"
        f"{'⚠️ ' + ticker + ' locked until ' + unlock_date + etf_note if not is_etf(ticker) else '✅ ETF — no restriction'}"
        f"{sync_note}\n\n"
        f"_/portfolio to see full update_"
    )

    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /compliance
# ─────────────────────────────────────────────────────

async def cmd_compliance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List every ticker currently under a 30-day compliance restriction.

    Shows the ticker, which direction was traded (BUY/SELL), the trade date,
    the unlock date, and how many days remain.  ETFs (GLD, SIVR) are always exempt
    and will never appear here.

    Triggered by /compliance.
    """
    restrictions = get_all_restrictions(TRADE_LOG)

    if not restrictions:
        msg = "✅ *No active restrictions*\n\nAll tickers are clear to trade."
    else:
        lines = ["🔒 *Active Compliance Restrictions*\n"]
        for r in restrictions:
            lines.append(
                f"• *{r['ticker']}* — {r['action']} on {r['trade_date']}\n"
                f"  Unlocks: {r['unlock_date']} ({r['days_left']} days left)"
            )
        lines.append(f"\n_ETFs (GLD, SIVR) always exempt_")
        msg = "\n".join(lines)

    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /clearance
# ─────────────────────────────────────────────────────

async def cmd_clearance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check whether a specific ticker is clear to trade right now.

    Usage: /clearance TICKER
    Example: /clearance NVDA

    Reports cleared/blocked status with the unlock date if blocked.
    Delegates entirely to compliance.check_clearance().

    Triggered by /clearance TICKER.
    """
    if not context.args:
        await update.message.reply_text("Usage: /clearance TICKER\nExample: /clearance NVDA")
        return

    ticker = context.args[0].upper()
    result = check_clearance(ticker, TRADE_LOG)
    await update.message.reply_text(result["message"])

# ─────────────────────────────────────────────────────
# /goal
# ─────────────────────────────────────────────────────

async def cmd_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show progress toward the $1M goal and year-by-year projections.

    Displays:
      - Current portfolio vs $1M target with percentage progress
      - Three CAGR scenarios (floor 16.8%, target 18.0%, stretch 20.0%)
      - Year-by-year projected values at the target CAGR
      - Contribution runway (months/dollars done vs remaining)

    Triggered by /goal.
    """
    _, _, total = get_portfolio_totals()

    progress = goal_progress(total)
    contribs = remaining_contributions()

    proj_floor   = project_portfolio(total, cagr=CAGR_FLOOR)
    proj_target  = project_portfolio(total, cagr=CAGR_TARGET)
    proj_stretch = project_portfolio(total, cagr=CAGR_STRETCH)

    def fmt_proj(v):
        if _privacy_mode:
            return "＊＊＊"
        if v >= 1_000_000:
            s = f"{v / 1_000_000:.2f}".rstrip('0').rstrip('.')
            return f"${s}M"
        return f"${round(v / 1000)}K"

    lines = [
        "🎯 *KiKo Goal Tracker*\n",
        f"Portfolio: {_mv_b(total)}",
        f"Progress: {progress['progress_pct']}% of {'＊＊＊' if _privacy_mode else '$1,000,000'}",
        f"Time left: {progress['years_left']} years\n",
        "📊 *CAGR Targets*",
        f"🟢 Floor:   {CAGR_FLOOR}% → {fmt_proj(proj_floor.get(2035, 0))}",
        f"🎯 Target:  {CAGR_TARGET}% → {fmt_proj(proj_target.get(2035, 0))}",
        f"🚀 Stretch: {CAGR_STRETCH}% → {fmt_proj(proj_stretch.get(2035, 0))}\n",
        f"📈 *Year by Year (Target {CAGR_TARGET}%)*",
    ]

    for y1, y2 in [(2027, 2030), (2032, 2034)]:
        lines.append(
            f"{y1}: {fmt_proj(proj_target.get(y1, 0))}  "
            f"{y2}: {fmt_proj(proj_target.get(y2, 0))}"
        )
    v_2035 = proj_target.get(2035, 0)
    lines.append(f"2035: {fmt_proj(v_2035)}{' ✅' if v_2035 >= GOAL_AMOUNT else ''}\n")

    lines += [
        "💰 *Contributions*",
        f"Done:      ${_mv(contribs['contributed_so_far'])} ({contribs['months_done']} months)",
        f"Remaining: ${_mv(contribs['remaining_to_contribute'])} ({contribs['months_remaining']} months)\n",
        f"Status: 🎯 Targeting {CAGR_TARGET}% CAGR",
    ]

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /limits
# ─────────────────────────────────────────────────────

async def cmd_limits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display all GBM-derived buy and sell limit prices with analyst target sanity checks.

    Two sections:
      BUY LIMITS  — tickers in BUY_LIMIT_SIGMAS; analyst low shown for comparison
      SELL LIMITS — tickers in SELL_LIMIT_SIGMAS; analyst mean shown for comparison

    Distance column (Dist) shows how far the current price is from the limit.
    🔥 flag appears when within 3% — the alert threshold used by check_limit_alerts().

    Triggered by /limits.
    """
    await update.message.reply_text("⏳ Fetching prices + analyst targets...")

    all_tickers = list(BUY_LIMIT_SIGMAS.keys()) + list(SELL_LIMIT_SIGMAS.keys())
    prices  = get_all_prices(all_tickers)
    analyst = get_analyst_targets(all_tickers)
    ma50s   = get_all_ma50s(all_tickers)
    buy_limits, sell_limits = calculate_gbm_limits(prices, BUY_LIMIT_SIGMAS, SELL_LIMIT_SIGMAS, ma50s)

    lines = [
        "📋 *Limit Orders — GBM 51% / 6mo*\n",
        "*BUY LIMITS* _(analyst low = sanity check)_\n```",
        f"{'Tkr':<6} {'Limit':>7} {'Price':>7} {'Dist':>6}  {'Anlst↓':>8}",
        "─" * 42,
    ]

    for ticker, limit in buy_limits.items():
        price = prices.get(ticker, 0)
        if price <= 0:
            continue
        dist   = ((price - limit) / price) * 100
        flag   = " 🔥" if dist <= 3 else ""
        a_low  = analyst.get(ticker, {}).get("low")
        a_str  = f"${a_low:,.0f}" if a_low else "—"
        lines.append(
            f"{ticker:<6} ${limit:>6,.0f} ${price:>6,.0f} {dist:>+5.1f}%  {a_str}{flag}"
        )

    lines += [
        "```\n*SELL LIMITS* _(analyst mean = sanity check)_\n```",
        f"{'Tkr':<6} {'Limit':>7} {'Price':>7} {'Dist':>6}  {'Anlst~':>8}",
        "─" * 42,
    ]

    for ticker, limit in sell_limits.items():
        price = prices.get(ticker, 0)
        if price <= 0:
            continue
        dist   = ((limit - price) / price) * 100
        flag   = " 🔥" if dist <= 3 else ""
        a_mean = analyst.get(ticker, {}).get("mean")
        a_str  = f"${a_mean:,.0f}" if a_mean else "—"
        lines.append(
            f"{ticker:<6} ${limit:>6,.0f} ${price:>6,.0f} {dist:>+5.1f}%  {a_str}{flag}"
        )

    lines += [
        "```",
        "_Anlst↓ = analyst low target (buy reference)_",
        "_Anlst~ = analyst mean target (sell reference)_",
        "_🔥 = within 3% of trigger_",
    ]

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /stock
# ─────────────────────────────────────────────────────

async def cmd_stock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Fetch live price and technical indicators for any ticker.

    Usage: /stock TICKER
    Example: /stock NVDA

    Displays:
      - Current price and today's % change
      - RSI(14) with overbought (>70) / oversold (<30) / neutral label
      - 50-day and 200-day moving averages with above/below status
      - Overall trend (Bullish / Bearish / Mixed)
      - Portfolio metadata: tier, target allocation, GBM buy limit

    Triggered by /stock TICKER.
    """
    if not context.args:
        await update.message.reply_text("Usage: /stock TICKER\nExample: /stock NVDA")
        return

    ticker = context.args[0].upper()
    await update.message.reply_text(f"⏳ Fetching {ticker} data...")

    tech = get_technicals(ticker)
    if "error" in tech:
        await update.message.reply_text(f"❌ Error fetching {ticker}: {tech['error']}")
        return

    change = get_day_change(ticker)
    tier = TIERS.get(ticker, "—")
    tier_name = TIER_NAMES.get(tier, "—")
    target = OPTIMAL_ALLOCATIONS.get(ticker, "—")
    _buy_lims, _ = calculate_gbm_limits({ticker: tech["price"]}, BUY_LIMIT_SIGMAS, {}, {ticker: tech["ma50"]})
    buy_limit = f"${_buy_lims[ticker]:,.2f}" if ticker in _buy_lims else "—"

    rsi_label = (
        "🔴 Overbought" if tech["rsi"] > 70 else
        "🟢 Oversold" if tech["rsi"] < 30 else
        "🟡 Neutral"
    )

    trend_emoji = "📈" if tech["trend"] == "Bullish" else "📉" if tech["trend"] == "Bearish" else "➡️"

    msg = (
        f"📊 *{ticker}*\n\n"
        f"Price: *${tech['price']:,.2f}* "
        f"({change.get('emoji','')}{change.get('change_pct', 0):+.2f}% today)\n\n"
        f"*Technicals:*\n"
        f"RSI (14): {tech['rsi']} — {rsi_label}\n"
        f"50-day MA: ${tech['ma50']:,.2f} "
        f"({'above' if tech['above_50ma'] else 'below'})\n"
        f"200-day MA: ${tech.get('ma200', 0):,.2f} "
        f"({'above' if tech['above_200ma'] else 'below'})\n"
        f"Trend: {trend_emoji} {tech['trend']}\n\n"
        f"*Portfolio Info:*\n"
        f"Tier: {tier} — {tier_name}\n"
        f"Target allocation: {target}%\n"
        f"Buy limit: {buy_limit}\n\n"
        f"_/thesis {ticker} for investment thesis_"
    )

    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /thesis
# ─────────────────────────────────────────────────────

async def cmd_thesis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Retrieve the investment thesis for a ticker from 5_thesis.md on GitHub.

    Usage: /thesis TICKER
    Example: /thesis NVDA

    Searches the thesis file for a "### TICKER" section header and returns up to
    40 lines from that section.  Each ticker in the portfolio has a dedicated
    section in 5_thesis.md explaining why it is held and what the exit thesis is.

    Triggered by /thesis TICKER.
    """
    if not context.args:
        await update.message.reply_text("Usage: /thesis TICKER\nExample: /thesis NVDA")
        return

    ticker = context.args[0].upper()
    thesis_content = read_file("thesis")

    # Extract the section for this ticker
    lines = thesis_content.split("\n")
    capture = False
    section = []

    for line in lines:
        if f"### {ticker}" in line:
            capture = True
        elif capture and line.startswith("### ") and ticker not in line:
            break
        if capture:
            section.append(line)

    if section:
        # Trim to reasonable Telegram message length
        text = "\n".join(section[:40])
        await update.message.reply_text(
            f"📖 *Thesis: {ticker}*\n\n{text}",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            f"❌ No thesis found for {ticker}. Check 5_thesis.md"
        )

# ─────────────────────────────────────────────────────
# /cash
# ─────────────────────────────────────────────────────

async def cmd_cash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """View or update the current cash balance.

    Three sub-commands:
        /cash            — show current balance
        /cash add 5000   — deposit $5,000 (adds to existing balance)
        /cash set 12000  — correct the balance to exactly $12,000

    The "add" subcommand is used for monthly contributions ($1,500/month).
    The "set" subcommand is used when the balance drifts due to dividends,
    interest, or a manual correction.

    All changes are persisted to holdings.json on GitHub.

    Triggered by /cash [add|set] [amount].
    """
    global CASH

    args = context.args  # e.g. ["add", "5000"] or ["set", "12000"] or []

    if not args:
        msg = (
            f"💵 *Cash Position*\n\n"
            f"Available cash: {_mv_b(CASH, ',.2f')}\n\n"
            f"_Use /rebalance to see deployment priorities_\n"
            f"_Use `/cash add <amount>` to deposit funds_\n"
            f"_Use `/cash set <amount>` to correct cash balance_"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")
        return

    if len(args) != 2 or args[0].lower() not in ("add", "set"):
        await update.message.reply_text(
            "Usage:\n"
            "`/cash` — show balance\n"
            "`/cash add 5000` — deposit funds\n"
            "`/cash set 12000` — correct balance",
            parse_mode="Markdown"
        )
        return

    try:
        amount = float(args[1].replace(",", ""))
    except ValueError:
        await update.message.reply_text("❌ Invalid amount. Example: `/cash add 5000`", parse_mode="Markdown")
        return

    if amount <= 0:
        await update.message.reply_text("❌ Amount must be positive.", parse_mode="Markdown")
        return

    subcommand = args[0].lower()
    old_cash = CASH

    if subcommand == "add":
        CASH = round(CASH + amount, 2)
        action_line = f"Deposited: +{_mv_b(amount, ',.2f')}"
    else:  # set
        CASH = round(amount, 2)
        action_line = f"Adjusted from {_mv_b(old_cash, ',.2f')} → {_mv_b(CASH, ',.2f')}"

    today = datetime.now().strftime("%Y-%m-%d")
    sync_ok = write_json("holdings", {
        "last_updated": today,
        "cash": CASH,
        "positions": {
            t: {"shares": d["shares"], "avg_cost": d["avg_cost"]}
            for t, d in HOLDINGS.items()
        }
    })

    sync_note = "" if sync_ok else "\n⚠️ _GitHub sync failed — holdings.json not updated_"
    msg = (
        f"✅ *Cash Updated*\n\n"
        f"{action_line}\n"
        f"New balance: {_mv_b(CASH, ',.2f')}"
        f"{sync_note}"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /signals
# ─────────────────────────────────────────────────────

async def cmd_signals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Run a full signal scan across all active positions and display results.

    Delegates to signals.scan_signals() which scores each position against
    multi-factor buy/sell criteria.  Results are formatted by format_signals_message()
    and include limit alerts, sell signals, buy signals, and watch list.

    Triggered by /signals.
    """
    await update.message.reply_text("⏳ Scanning all positions...")

    holdings, _, total = get_portfolio_totals()

    signals = scan_signals(holdings, total)
    msg = format_signals_message(signals)

    await update.message.reply_text(msg, parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /cagr
# ─────────────────────────────────────────────────────

async def cmd_cagr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display the CAGR dashboard — actual performance vs required rate.

    Shows:
      - Actual annualized return since Jan 1, 2026 baseline
      - Required CAGR to hit $1M by Dec 2035 from today's value
      - 2035 projections at floor / target / stretch rates
      - Contribution runway

    Note: If less than 12 months have elapsed since the baseline date, the
    annualized CAGR figure is flagged with ⚠️ <1yr because short periods
    produce highly volatile annualized numbers.

    Triggered by /cagr.
    """
    _, _, total = get_portfolio_totals()

    # Actual return since baseline
    start_dt = datetime.strptime(CONTRIBUTION_START, "%Y-%m-%d")
    months_elapsed = (
        (datetime.now().year - start_dt.year) * 12
        + (datetime.now().month - start_dt.month)
    )
    pct_return = ((total - BASELINE_VALUE) / BASELINE_VALUE) * 100
    actual_cagr = calculate_cagr(BASELINE_VALUE, total, CONTRIBUTION_START)
    sample_note = " ⚠️ <1yr" if months_elapsed < 12 else ""

    # Dynamic required CAGR from today
    req_cagr = calculate_required_cagr(total)
    if req_cagr <= CAGR_FLOOR:
        req_label = f"🟢 {req_cagr}% ↓  (beating floor {CAGR_FLOOR}%)"
    elif req_cagr <= CAGR_TARGET:
        req_label = f"🟡 {req_cagr}% ↑  (above floor, within target)"
    else:
        req_label = f"🔴 {req_cagr}% ↑  (above target {CAGR_TARGET}% — behind pace)"

    # 2035 projections from current value
    _proj = get_tiered_projections(total)
    proj_floor, proj_target, proj_stretch = _proj["floor"], _proj["target"], _proj["stretch"]

    contribs = remaining_contributions()

    lines = [
        f"📈 *CAGR Tracker — {datetime.now().strftime('%b %d, %Y')}*\n",
        f"Portfolio: {_mv_b(total)} | Baseline: ${_mv(BASELINE_VALUE)}\n",
        "*Actual Return (since Jan 2026)*",
        f"Raw return:  {pct_return:+.1f}% over {months_elapsed} months",
        f"Annualized:  {actual_cagr:+.1f}%{sample_note}\n",
        "*Required CAGR to Hit $1M by Dec 2035*",
        req_label + "\n",
        "*2035 Projections from Today*",
        f"🟢 Floor   {CAGR_FLOOR}% → ${_mv(proj_floor)}",
        f"🎯 Target  {CAGR_TARGET}% → ${_mv(proj_target)}",
        f"🚀 Stretch {CAGR_STRETCH}% → ${_mv(proj_stretch)}\n",
        "*Contribution Runway*",
        f"Invested:  ${_mv(contribs['contributed_so_far'])} ({contribs['months_done']} months)",
        f"Remaining: ${_mv(contribs['remaining_to_contribute'])} ({contribs['months_remaining']} months)",
    ]

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /update_sigmas
# ─────────────────────────────────────────────────────

async def cmd_privacy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Toggle privacy mode — hides all dollar amounts and share counts.

    Usage:
        /privacy        — toggle on/off
        /privacy on     — enable explicitly
        /privacy off    — disable explicitly

    When ON:  every dollar amount and share count in bot replies shows as ***.
              Percentages, prices (public market data), and allocation targets
              are still visible — enough to demonstrate how the bot works.
    When OFF: all real values are shown (default).

    State is in-memory only — restarting the bot resets to OFF.
    """
    global _privacy_mode

    args = context.args
    if args:
        if args[0].lower() == "on":
            _privacy_mode = True
        elif args[0].lower() == "off":
            _privacy_mode = False
        else:
            await update.message.reply_text(
                "Usage: `/privacy` to toggle, or `/privacy on|off`",
                parse_mode="Markdown"
            )
            return
    else:
        _privacy_mode = not _privacy_mode

    if _privacy_mode:
        status = "🔒 *Privacy Mode: ON*"
        detail = (
            "Dollar amounts and share counts are now hidden.\n\n"
            "What's visible: allocation %, drift %, G/L%, stock prices, GBM limits, signals.\n"
            "What's hidden:  portfolio value, position sizes, cash, cost basis, projections."
        )
    else:
        status = "🔓 *Privacy Mode: OFF*"
        detail = "All real values are now visible."

    await update.message.reply_text(
        f"{status}\n\n{detail}\n\n_Use /privacy to toggle_",
        parse_mode="Markdown"
    )


async def cmd_update_sigmas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Recalculate BUY_LIMIT_SIGMAS from 2 years of historical price data.

    Calls update_sigmas.update_buy_limit_sigmas() which:
      1. Fetches 2 years of daily prices for every ticker in BUY_LIMIT_SIGMAS.
      2. Computes annualized historical volatility (σ = daily_std × √252).
      3. Rewrites the BUY_LIMIT_SIGMAS block in config/settings.py.

    After writing, the module is hot-reloaded via importlib so the updated
    sigmas take effect without restarting the bot.  The reply shows every ticker's
    new sigma percentage.

    Note: Requires a bot restart for the new values to propagate to all
    already-imported modules (importlib.reload only updates the reloaded module's
    namespace, not references cached in other modules).

    This is also called automatically by routine_quarterly() on the 1st of each quarter.

    Triggered by /update_sigmas.
    """
    try:
        # Import here to avoid circular imports
        from update_sigmas import update_buy_limit_sigmas

        await update.message.reply_text("🔄 Calculating historical volatilities...\nThis may take 1-2 minutes.", parse_mode="Markdown")

        # Run the update (this will modify settings.py)
        update_buy_limit_sigmas()

        # Reload the updated sigmas
        import importlib
        import config.settings
        importlib.reload(config.settings)
        from config.settings import BUY_LIMIT_SIGMAS

        # Show the updated values
        lines = ["✅ *BUY_LIMIT_SIGMAS Updated*\n"]
        for ticker in sorted(BUY_LIMIT_SIGMAS.keys()):
            vol_pct = BUY_LIMIT_SIGMAS[ticker] * 100
            lines.append(f"`{ticker}`: {vol_pct:.1f}%")

        lines.append("\n*Note:* Restart bot to use new values in calculations.")

        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    except Exception as e:
        await update.message.reply_text(f"❌ Error updating sigmas: {str(e)}", parse_mode="Markdown")

# ─────────────────────────────────────────────────────
# /news — Macro news brief (Google Search grounding)
# ─────────────────────────────────────────────────────

async def cmd_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate a 48-hour macro news brief with gold/silver levels and AI cake analysis.

    Uses Gemini with Google Search grounding for real-time events.  Takes 30-60s.
    Rate-limited to one call per 2 minutes.
    """
    await update.message.chat.send_action("typing")
    await update.message.reply_text(
        "📰 Pulling last 48h macro news + live gold/silver levels…\n"
        "_This takes 30–60 seconds._",
        parse_mode="Markdown",
    )

    try:
        holdings, _, _ = get_portfolio_totals()
        response = fetch_financial_news(holdings=holdings, cash=CASH)

        chunks = [response[i:i + 4000] for i in range(0, len(response), 4000)]
        for chunk in chunks:
            try:
                await update.message.reply_text(chunk, parse_mode="Markdown")
            except Exception:
                await update.message.reply_text(chunk)

    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {str(e)}\n\nTry /news again in a moment.",
            parse_mode="Markdown",
        )


# ─────────────────────────────────────────────────────
# /sentiment — X (Twitter) sentiment scan
# ─────────────────────────────────────────────────────

async def cmd_sentiment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Scan X/Twitter sentiment for portfolio holdings or a single ticker.

    Usage:
        /sentiment          — all holdings + macro themes
        /sentiment NVDA     — single ticker focus

    Uses Grok native x_search to read real X posts from the last 48h.
    """
    ticker = context.args[0].upper() if context.args else None
    focus = f" for *{ticker}*" if ticker else ""

    await update.message.chat.send_action("typing")
    await update.message.reply_text(
        f"𝕏 Scanning X sentiment{focus} (last 48h)…\n"
        "_This takes 30–60 seconds._",
        parse_mode="Markdown",
    )

    try:
        holdings, _, _ = get_portfolio_totals()
        response = fetch_x_sentiment(holdings=holdings, cash=CASH, ticker=ticker)

        chunks = [response[i:i + 4000] for i in range(0, len(response), 4000)]
        for chunk in chunks:
            try:
                await update.message.reply_text(chunk, parse_mode="Markdown")
            except Exception:
                await update.message.reply_text(chunk)

    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {str(e)}\n\nTry /sentiment again in a moment.",
            parse_mode="Markdown",
        )


# ─────────────────────────────────────────────────────
# Free-Form Chat (via MessageHandler, not CommandHandler)
# ─────────────────────────────────────────────────────

async def cmd_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle free-form natural language messages with Gemini AI.
    
    Any message that doesn't start with "/" is routed here.
    
    Enriches user message with full portfolio context (holdings, signals, 
    compliance, goal progress) and sends to Gemini for analysis.
    
    Returns:
        Gemini's insight + analysis (recommendations only — no auto-execution).
    """
    user_message = update.message.text
    
    if not user_message or user_message.strip() == "":
        return
    
    # Show typing indicator
    await update.message.chat.send_action("typing")
    
    try:
        # Get current portfolio state
        holdings, total_stocks, total = get_portfolio_totals()
        
        # Call Gemini with context
        response = await chat_with_gemini(
            user_message,
            holdings=holdings,
            cash=CASH,
            trade_log=TRADE_LOG
        )
        
        # Split and send — Telegram caps messages at 4096 chars
        chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
        for chunk in chunks:
            try:
                await update.message.reply_text(chunk, parse_mode="Markdown")
            except Exception:
                await update.message.reply_text(chunk)
        
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {str(e)}\n\n"
            f"Try using `/portfolio`, `/holdings`, or `/signals` instead.",
            parse_mode="Markdown"
        )
