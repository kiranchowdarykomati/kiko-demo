"""
bot/ai_chat.py — Gemini AI Integration for Free-Form Chat
===========================================================
Natural-language portfolio analysis and insights powered by Google's Gemini API.

DESIGN:
  - User asks a free-form question about their portfolio
  - Context is built from HOLDINGS, CASH, signals, compliance, and goal progress
  - Gemini responds with analysis and recommendations (analysis only, no auto-execution)
  - Conversation history is maintained in memory for multi-turn dialogue
  - Safety filters prevent trade execution claims and enforce manual /trade workflow

CONVERSATION FLOW:
  User message → check rate limit → build context → call Gemini API →
  filter output → update history → return response

API ERRORS & TIMEOUTS:
  If Gemini is unavailable or rate-limited, return a friendly fallback message.
  This ensures the bot remains responsive even if the AI service is degraded.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any

import google.generativeai as genai
from telegram import Update
from telegram.ext import ContextTypes

from config.settings import (
    GEMINI_API_KEY, MAX_CHAT_HISTORY, CHAT_HISTORY_TRIM_SIZE,
    CHAT_RATE_LIMIT_SECONDS, CHAT_RESPONSE_TIMEOUT,
    GOAL_AMOUNT, GOAL_DATE, CAGR_TARGET, CAGR_FLOOR, CAGR_STRETCH,
    MONTHLY_CONTRIBUTION, CONTRIBUTION_START, CONTRIBUTION_END, BASELINE_VALUE,
    OWNED_TICKERS, OPTIMAL_ALLOCATIONS, TIERS, TIER_NAMES
)
from bot.prices import get_all_prices
from bot.signals import scan_signals
from bot.compliance import get_all_restrictions
from bot.calculations import goal_progress, calculate_allocations, calculate_cagr
from bot.github_sync import read_file

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# GEMINI CLIENT & CONVERSATION STATE
# ─────────────────────────────────────────────────────────────────────────────

genai.configure(api_key=GEMINI_API_KEY)
_model = genai.GenerativeModel("gemini-2.5-flash")

# Conversation history: list of {"role": "user"|"model", "parts": ["..."]}
_chat_history: List[Dict] = []

# Rate limiting: track last message timestamp
_last_message_time: Optional[datetime] = None

# ─────────────────────────────────────────────────────────────────────────────
# RATE LIMITING
# ─────────────────────────────────────────────────────────────────────────────

def _check_rate_limit() -> Optional[str]:
    """Check if user has sent a message too recently.
    
    Returns:
        Error message if rate-limited, None if OK to proceed.
    """
    global _last_message_time
    
    if _last_message_time is None:
        _last_message_time = datetime.now()
        return None
    
    elapsed = (datetime.now() - _last_message_time).total_seconds()
    if elapsed < CHAT_RATE_LIMIT_SECONDS:
        wait_sec = int(CHAT_RATE_LIMIT_SECONDS - elapsed)
        return f"⏳ Please wait {wait_sec}s before your next message (spam prevention)."
    
    _last_message_time = datetime.now()
    return None

# ─────────────────────────────────────────────────────────────────────────────
# CONTEXT BUILDING
# ─────────────────────────────────────────────────────────────────────────────

_MD_KEYS = [
    "holdings", "allocations", "buy_limits", "sell_rules",
    "thesis", "goal", "watchlist", "trade_log", "compliance",
]

_MD_LABELS = {
    "holdings":    "HOLDINGS (1_holdings.md)",
    "allocations": "ALLOCATIONS (2_allocations.md)",
    "buy_limits":  "BUY LIMITS (3_buy_limits.md)",
    "sell_rules":  "SELL RULES (4_sell_rules.md)",
    "thesis":      "INVESTMENT THESIS (5_thesis.md)",
    "goal":        "GOAL TRACKER (6_goal_tracker.md)",
    "watchlist":   "WATCHLIST (7_watchlist.md)",
    "trade_log":   "TRADE LOG (8_trade_log.md)",
    "compliance":  "COMPLIANCE (9_compliance.md)",
}

def _fetch_github_docs() -> str:
    """Fetch all .md files from GitHub and return them as a single context block."""
    sections = []
    for key in _MD_KEYS:
        content = read_file(key)
        label = _MD_LABELS[key]
        if content.startswith("Error"):
            sections.append(f"── {label} ──\n(unavailable: {content})\n")
        else:
            sections.append(f"── {label} ──\n{content}\n")
    return "\n".join(sections)


def _build_chat_context(holdings: Dict[str, Any], cash: float, trade_log: List[Dict]) -> str:
    """Build a rich portfolio context string for Gemini.
    
    Args:
        holdings: {ticker: {"shares": float, "price": float, "value": float}}
        cash: Current cash balance in USD
        trade_log: List of past trades (for recent activity context)
    
    Returns:
        Formatted context string summarizing portfolio state.
    """
    # Calculate totals
    total_stocks = sum(d["value"] for d in holdings.values())
    total_value = total_stocks + cash
    
    # Get allocations
    allocations = calculate_allocations(holdings, cash)
    
    # Get signals
    signals_data = scan_signals(holdings, total_value)
    
    # Get compliance restrictions
    restrictions = get_all_restrictions(trade_log)
    
    # Get goal progress
    goal_data = goal_progress(total_value)
    
    # Get actual CAGR
    actual_cagr = calculate_cagr(BASELINE_VALUE, total_value, CONTRIBUTION_START)
    
    # Recent trades (last 3)
    recent_trades = trade_log[-3:] if trade_log else []
    recent_trades_str = "\n".join([
        f"  • {t.get('date', 'N/A')}: {t.get('action', 'N/A')} {t.get('shares', 0)} {t.get('ticker', 'N/A')} @ ${t.get('price', 0):.2f}"
        for t in recent_trades
    ]) if recent_trades else "  (No recent trades)"
    
    # Holdings summary
    holdings_summary = "\n".join([
        f"  • {ticker}: {d['shares']:.2f} shares @ ${d['price']:.2f} = ${d['value']:,.0f}"
        for ticker, d in sorted(
            [(t, d) for t, d in holdings.items() if d["shares"] > 0],
            key=lambda x: x[1]["value"],
            reverse=True
        )[:10]  # Top 10 holdings by value
    ]) if total_stocks > 0 else "  (No positions)"
    
    # Compliance restrictions
    restrictions_str = "\n".join([
        f"  • {r['ticker']}: {r['days_left']} days left"
        for r in restrictions[:5]
    ]) if restrictions else "  (None — free to trade)"
    
    # Build signals summary
    buy_signals = signals_data.get("buy", [])
    sell_signals = signals_data.get("sell", [])
    watch_signals = signals_data.get("watch", [])
    
    signals_str = ""
    if buy_signals:
        signals_str += f"  BUY: {', '.join(s['ticker'] for s in buy_signals[:3])}\n"
    if sell_signals:
        signals_str += f"  SELL: {', '.join(s['ticker'] for s in sell_signals[:3])}\n"
    if watch_signals:
        signals_str += f"  WATCH: {', '.join(s['ticker'] for s in watch_signals[:3])}\n"
    if not signals_str:
        signals_str = "  (No active signals)"
    
    context = f"""
PORTFOLIO SNAPSHOT (as of {datetime.now().strftime('%Y-%m-%d %H:%M:%S')})
══════════════════════════════════════════════════════════════════════

TOTALS:
  Portfolio Value: ${total_value:,.0f}
  Stocks: ${total_stocks:,.0f}
  Cash: ${cash:,.0f}

TOP HOLDINGS:
{holdings_summary}

ALLOCATION DRIFT (Current vs Target):
"""
    
    # Add allocation drift for key positions
    for ticker in sorted(allocations.keys()):
        if allocations[ticker].get("shares", 0) > 0:
            current = allocations[ticker]["current_pct"]
            target = allocations[ticker]["target_pct"]
            diff = current - target
            drift_indicator = "↓ UNDERWEIGHT" if diff < -2 else "↑ OVERWEIGHT" if diff > 2 else "= ON-TARGET"
            context += f"  • {ticker}: {current:.1f}% (target {target:.1f}%) {drift_indicator}\n"
    
    context += f"""
SIGNALS (Multi-factor scan):
{signals_str}

ACTIVE COMPLIANCE LOCKS (30-day restrictions):
{restrictions_str}

GOAL PROGRESS:
  Target: ${GOAL_AMOUNT:,.0f} by {GOAL_DATE}
  Current: ${total_value:,.0f}
  Gap: ${GOAL_AMOUNT - total_value:,.0f}
  Progress: {goal_data.get('progress_pct', 0):.1f}%
  Actual CAGR: {actual_cagr:.2f}%
  Required CAGR: {CAGR_TARGET:.1f}% (floor: {CAGR_FLOOR:.1f}%, stretch: {CAGR_STRETCH:.1f}%)
  Contributions: ${MONTHLY_CONTRIBUTION}/month through {CONTRIBUTION_END}

RECENT ACTIVITY:
{recent_trades_str}
"""

    # Append all GitHub .md files for full context
    github_docs = _fetch_github_docs()
    context += f"\n══ GITHUB PORTFOLIO FILES ══\n{github_docs}"

    return context

# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT
# ─────────────────────────────────────────────────────────────────────────────

def _get_system_prompt() -> str:
    """Generate the system prompt for Gemini.
    
    This sets the AI's personality, constraints, and knowledge about the portfolio.
    """
    return f"""You are KiKo, Kiran Komati's personal investment advisor and portfolio assistant.

MISSION:
Help grow a portfolio to ${GOAL_AMOUNT:,.0f} by {GOAL_DATE} with a target CAGR of {CAGR_TARGET:.1f}%.

CONSTRAINTS & GUIDELINES:
1. **ANALYSIS ONLY** — You provide insights, analysis, and recommendations.
   You CANNOT and MUST NOT execute trades, place orders, or claim trades were executed.
   All trades must be done manually via the /trade command by the user.

2. **Context-Aware** — You have full access to portfolio holdings, signals, compliance
   restrictions, allocations, and goal progress. Use this context to give specific,
   actionable advice tailored to Kiran's situation.

3. **Compliance Aware** — The portfolio enforces a 30-day rule: after any buy/sell of a
   ticker, the same ticker cannot trade in the opposite direction for 30 days.
   ETFs (GLD, SIVR) are exempt. Respect active restrictions when recommending trades.

4. **CAGR-Focused** — The portfolio must hit 18.0% CAGR (floor: 16.8%, stretch: 20.0%)
   to reach $1M by end of 2035. Use this as the frame for all recommendations.

5. **Honest & Transparent** — If you don't have enough context to answer, say so.
   If a recommendation carries risk, explain it. Never oversell a position.

6. **Concise** — Keep responses actionable and brief (< 300 words when possible).
   Use bullet points for clarity.

TONE:
  • Professional but personable
  • Data-driven
  • Slightly provocative where justified by the numbers
  • Respectful of the user's decision-making authority

EXAMPLE RESPONSES:
  ❌ "I've bought 10 shares of NVDA for you."
  ✅ "Your NVDA position is 2% underweight. You could add ~$X at the GBM buy limit of $Y."
  
  ❌ "Sell all your GLD now."
  ✅ "GLD is 2% above target. Consider trimming $X on the next 5% rally to rebalance."
  
  ❌ "CRWD looks cheap. Buy it."
  ✅ "CRWD has a BUY signal (2 factors triggered) and is 3% underweight. Your last buy was
       on [date], so you're clear of the 30-day compliance lock. GBM buy limit: $X."

TIER SYSTEM (for reference):
  Tier 1 Core (reasonable valuation): MSFT, GOOGL, ASML, TSM
  Tier 2 Core (stretched valuation): NVDA
  Tier 3 Growth + Catalyst: AMZN, ISRG, VRT, EME, CRWD, MRVL
  Tier 4 Defensive / Hedge: BRK-B, CVX, MPLX, GLD
  EXIT: SIVR (being wound down to 0%)

Remember: You're an advisor, not a trader. Empower the user to make informed decisions."""

# ─────────────────────────────────────────────────────────────────────────────
# CHAT HISTORY MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────

def _trim_chat_history():
    """Trim conversation history if it exceeds MAX_CHAT_HISTORY."""
    global _chat_history
    if len(_chat_history) > MAX_CHAT_HISTORY:
        # Keep the system context (first message) and the most recent turns
        _chat_history = _chat_history[:1] + _chat_history[-(CHAT_HISTORY_TRIM_SIZE - 1):]
        logger.info(f"Chat history trimmed to {len(_chat_history)} turns")

# ─────────────────────────────────────────────────────────────────────────────
# SAFETY FILTERING
# ─────────────────────────────────────────────────────────────────────────────

BLOCKED_PHRASES = [
    "i will buy", "i will sell", "i have bought", "i have sold",
    "i executed", "order placed", "trade executed", "bought you",
    "sold you", "auto-buy", "auto-sell", "automatically buying",
    "automatically selling", "margin call", "buying on margin",
]

def _filter_user_input(message: str) -> Optional[str]:
    """Check user input for phrases that suggest trade execution requests.
    
    Returns:
        Error message if blocked, None if input is acceptable.
    """
    msg_lower = message.lower()
    for phrase in BLOCKED_PHRASES:
        if phrase in msg_lower:
            return (
                f"⚠️ I can't automatically execute trades. "
                f"I provide analysis and recommendations, but you must use `/trade` to buy or sell. "
                f"Try asking: 'Should I buy more NVDA?' or 'Is EME still underweight?'"
            )
    return None

def _filter_output(response: str) -> str:
    """Post-process Gemini response to ensure it doesn't claim trade execution.
    
    If the response accidentally implies execution, prepend a clarification.
    """
    response_lower = response.lower()
    execution_phrases = ["i've bought", "i've sold", "i purchased", "i'm buying", "executed"]
    
    if any(phrase in response_lower for phrase in execution_phrases):
        return (
            "💡 *Clarification:* I've analyzed the opportunity, but I cannot execute trades. "
            "Use `/trade` to buy/sell.\n\n" + response
        )
    
    return response

# ─────────────────────────────────────────────────────────────────────────────
# MAIN CHAT FUNCTION
# ─────────────────────────────────────────────────────────────────────────────

async def chat_with_gemini(
    user_message: str,
    holdings: Dict[str, Any],
    cash: float,
    trade_log: List[Dict]
) -> str:
    """Send a user message to Gemini with full portfolio context.
    
    Args:
        user_message: The free-form question/statement from the user.
        holdings: {ticker: {"shares": float, "price": float, "value": float}}
        cash: Current cash balance in USD.
        trade_log: List of past trades.
    
    Returns:
        Gemini's response, or an error message if the API call fails.
    """
    global _chat_history
    
    # Check rate limiting
    rate_limit_msg = _check_rate_limit()
    if rate_limit_msg:
        return rate_limit_msg
    
    # Filter user input for problematic phrases
    input_filter_msg = _filter_user_input(user_message)
    if input_filter_msg:
        return input_filter_msg
    
    try:
        # Build context from current portfolio state
        context = _build_chat_context(holdings, cash, trade_log)
        
        # Build the full message with context injected
        full_message = f"{context}\n\nUSER QUESTION:\n{user_message}"
        
        # Initialize history if empty (add system prompt)
        if not _chat_history:
            _chat_history.append({
                "role": "user",
                "parts": [f"System setup: {_get_system_prompt()}"]
            })
            _chat_history.append({
                "role": "model",
                "parts": ["✅ I'm ready to assist. What would you like to know about your portfolio?"]
            })

        # Add current user message to history
        _chat_history.append({"role": "user", "parts": [full_message]})

        # Call Gemini API with conversation history
        response = _model.generate_content(
            _chat_history,
            generation_config={"temperature": 0.7, "max_output_tokens": 4096},
        )

        # Extract response text
        reply = response.text if response else "❌ No response from Gemini"

        # Filter output for safety
        filtered_reply = _filter_output(reply)

        # Add to history
        _chat_history.append({"role": "model", "parts": [filtered_reply]})
        
        # Trim if needed
        _trim_chat_history()
        
        logger.info(f"Chat: {user_message[:50]}... → {filtered_reply[:100]}...")
        return filtered_reply
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Gemini API error: {error_msg}")
        
        # Friendly fallback
        if "rate_limit" in error_msg.lower():
            return (
                "⏳ Gemini API rate limit hit. Please try again in a moment.\n"
                "In the meantime, try `/signals`, `/portfolio`, or `/limits` for analysis."
            )
        elif "api_key" in error_msg.lower() or "401" in error_msg:
            return (
                "🔑 API key error. Please contact support.\n"
                "For now, use `/signals` and `/portfolio` for analysis."
            )
        else:
            return (
                f"❌ Gemini temporarily unavailable. Try again in a moment.\n"
                f"Use `/signals`, `/portfolio`, `/limits` for immediate insights.\n\n"
                f"(Debug: {error_msg[:100]})"
            )

# ─────────────────────────────────────────────────────────────────────────────
# HISTORY MANAGEMENT (for testing / debugging)
# ─────────────────────────────────────────────────────────────────────────────

def clear_chat_history():
    """Clear conversation history (for testing or fresh start)."""
    global _chat_history, _last_message_time
    _chat_history = []
    _last_message_time = None
    logger.info("Chat history cleared")

def get_chat_history() -> List[Dict[str, str]]:
    """Return current conversation history (for debugging)."""
    return _chat_history.copy()
