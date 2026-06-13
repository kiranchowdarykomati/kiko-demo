"""
bot/calculations.py — Portfolio Math Engine
============================================
All quantitative computations live here:
  - GBM-derived buy/sell limit prices
  - Current-vs-target allocation analysis and rebalance actions
  - Portfolio value projection with monthly contributions
  - CAGR calculation (actual and required)
  - Goal progress toward $1M by 2035

No I/O happens in this module — it is pure math operating on the values passed in.
Every function is deterministic and side-effect-free, which makes it safe to call
from commands, routines, and the update_sigmas script without ordering concerns.
"""

import math
from datetime import datetime
from config.settings import (
    GOAL_AMOUNT, REQUIRED_CAGR, MONTHLY_CONTRIBUTION,
    CONTRIBUTION_END, OPTIMAL_ALLOCATIONS, REBALANCE_TRIGGER_PCT,
    CONTRIBUTION_START, CAGR_FLOOR, CAGR_TARGET, CAGR_STRETCH,
    GBM_HORIZON, GBM_Z
)


def calculate_gbm_limits(prices: dict, buy_sigmas: dict, sell_sigmas: dict, anchor_prices: dict = None) -> tuple:
    """Compute GBM-based buy and sell limit prices from current market prices.

    Uses the Geometric Brownian Motion first-passage-time formula:
        buy_limit  = anchor × exp(-GBM_Z × σ × √T)
        sell_limit = anchor × exp(+GBM_Z × σ × √T)

    GBM_Z and GBM_HORIZON are loaded from settings; they are calibrated so each
    limit has a 51% probability of being touched at least once in the next 6 months.

    Args:
        prices:        {ticker: current_price} — live prices from get_all_prices().
                       Used to confirm the ticker is actively trading (price > 0).
        buy_sigmas:    {ticker: annualized_vol} — tickers to generate buy limits for.
        sell_sigmas:   {ticker: annualized_vol} — tickers to generate sell limits for.
        anchor_prices: Optional {ticker: price} — smoothed prices (e.g. 50-day MA) to
                       use as the GBM starting point instead of spot price. Falls back
                       to spot price for any ticker not present in anchor_prices.

    Returns:
        (buy_limits, sell_limits) where each is {ticker: limit_price}.
        A ticker is omitted if its spot price is missing or zero.
    """
    sqrt_T = math.sqrt(GBM_HORIZON)
    _anchors = anchor_prices or {}

    buy_limits = {}
    for ticker, sigma in buy_sigmas.items():
        price = prices.get(ticker, 0)
        if price > 0:
            anchor = _anchors.get(ticker) or price
            buy_limits[ticker] = round(anchor * math.exp(-GBM_Z * sigma * sqrt_T), 2)

    sell_limits = {}
    for ticker, sigma in sell_sigmas.items():
        price = prices.get(ticker, 0)
        if price > 0:
            anchor = _anchors.get(ticker) or price
            sell_limits[ticker] = round(anchor * math.exp(GBM_Z * sigma * sqrt_T), 2)

    return buy_limits, sell_limits


def calculate_allocations(holdings: dict, total_value: float) -> dict:
    """Compare current portfolio weights against target allocations.

    Assigns an action label to each position based on how far it drifts from its
    target.  Thresholds (in percentage points):
        |diff| >= REBALANCE_TRIGGER_PCT (5%)  → 🔴 TRIM / 🔴 ADD  (urgent)
        |diff| >= 2%                          → ⚠️  Trim / 🟡 Add  (advisory)
        |diff| < 2%                           → ✅ Hold

    Args:
        holdings:    {ticker: {"shares": x, "price": y, "value": z}}
                     as returned by commands.enrich_holdings().
        total_value: Total portfolio value in USD (stocks + cash).

    Returns:
        {ticker: {
            "value":       current dollar value,
            "current_pct": weight as % of total,
            "target_pct":  weight from OPTIMAL_ALLOCATIONS,
            "diff":        current_pct - target_pct (positive = overweight),
            "action":      human-readable action string with emoji,
            "dollar_diff": USD amount to buy/sell to reach target
        }}
    """
    results = {}

    for ticker, data in holdings.items():
        value = data.get("value", 0)
        current_pct = (value / total_value * 100) if total_value > 0 else 0
        target_pct  = OPTIMAL_ALLOCATIONS.get(ticker, 0)
        diff        = current_pct - target_pct

        if abs(diff) >= REBALANCE_TRIGGER_PCT:
            action = "🔴 TRIM" if diff > 0 else "🔴 ADD"
        elif abs(diff) >= 2:
            action = "⚠️ Trim" if diff > 0 else "🟡 Add"
        else:
            action = "✅ Hold"

        results[ticker] = {
            "value":       value,
            "current_pct": round(current_pct, 1),
            "target_pct":  target_pct,
            "diff":        round(diff, 1),
            "action":      action,
            "dollar_diff": round((diff / 100) * total_value, 0),
        }

    return results


def calculate_cagr(
    start_value: float,
    current_value: float,
    start_date: str,
    end_date: str = None
) -> float:
    """Compute the annualized compound growth rate (CAGR) between two dates.

    Formula:  CAGR = (end_value / start_value)^(1/years) − 1

    Args:
        start_value:   Portfolio value at the start of the measurement period.
        current_value: Portfolio value at the end (or today if end_date is None).
        start_date:    ISO date string "YYYY-MM-DD" for the period start.
        end_date:      ISO date string for the period end; defaults to today.

    Returns:
        CAGR as a percentage (e.g., 18.5 means 18.5% annualized).
        Returns 0.0 when the period is too short or start_value is zero.
    """
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end   = datetime.strptime(end_date,   "%Y-%m-%d")
    years = (end - start).days / 365.25

    if years <= 0 or start_value <= 0:
        return 0.0

    cagr = ((current_value / start_value) ** (1 / years) - 1) * 100
    return round(cagr, 2)


def project_portfolio(
    current_value: float,
    years: int = 10,
    cagr: float = None
) -> dict:
    """Project portfolio value year by year, including monthly contributions.

    The projection uses monthly compounding with a constant annual rate.
    Contributions of MONTHLY_CONTRIBUTION are added each month until
    CONTRIBUTION_END (Dec 2030).  After that the portfolio grows on its own.

    The current calendar year (2026) is handled as a partial year — only the
    remaining months are projected so that the 2026 figure reflects where the
    portfolio will be at Dec 31, 2026 rather than a full-year extrapolation.

    Args:
        current_value: Current total portfolio value (stocks + cash).
        years:         Number of years to project forward (default 10).
        cagr:          Annual growth rate in percent; defaults to REQUIRED_CAGR.

    Returns:
        {year: projected_value} for each projected year (int → int).
    """
    if cagr is None:
        cagr = REQUIRED_CAGR

    rate         = cagr / 100
    monthly_rate = rate / 12

    contribution_end   = datetime.strptime(CONTRIBUTION_END,   "%Y-%m-%d")
    current_year       = datetime.now().year
    today              = datetime.now()
    end_of_2026        = datetime(2026, 12, 31)

    projections = {}
    value = current_value

    # Partial-year handling for 2026: grow only the remaining months of this year
    # so that projections[2026] represents the Dec 31 2026 balance, not a full year.
    if current_year == 2026 and today < end_of_2026:
        days_remaining        = (end_of_2026 - today).days
        months_remaining_2026 = max(1, round(days_remaining / 30.44))

        value = value * ((1 + monthly_rate) ** months_remaining_2026)

        if end_of_2026 <= contribution_end:
            # Future value of contributions still to be made in 2026
            fv_contrib_2026 = MONTHLY_CONTRIBUTION * (
                ((1 + monthly_rate) ** months_remaining_2026 - 1) / monthly_rate
            )
            value += fv_contrib_2026

        projections[2026] = round(value)

    # Full-year projections from 2027 onward
    for year_offset in range(1, years + 1):
        proj_year = current_year + year_offset
        if proj_year <= 2026:
            continue  # already handled above

        # How many months of contributions fall in this calendar year?
        months_of_contributions = 0
        if datetime(proj_year, 1, 1) <= contribution_end:
            if datetime(proj_year, 12, 31) <= contribution_end:
                months_of_contributions = 12
            else:
                months_of_contributions = contribution_end.month

        # Annual compounding on the running balance
        value = value * (1 + rate)

        # Add future value of monthly contributions within this year
        if months_of_contributions > 0:
            fv_contributions = MONTHLY_CONTRIBUTION * (
                ((1 + monthly_rate) ** months_of_contributions - 1) / monthly_rate
            )
            value += fv_contributions

        projections[proj_year] = round(value)

    return projections


def get_tiered_projections(current_value: float) -> dict:
    """Return 2035 projected values for all three CAGR scenarios.

    A convenience wrapper so callers don't need to call project_portfolio
    three times and extract the 2035 key each time.

    Args:
        current_value: Current total portfolio value in USD.

    Returns:
        {"floor": int, "target": int, "stretch": int}
        — projected 2035 portfolio values at floor/target/stretch CAGR rates.
    """
    return {
        "floor":   project_portfolio(current_value, cagr=CAGR_FLOOR).get(2035, 0),
        "target":  project_portfolio(current_value, cagr=CAGR_TARGET).get(2035, 0),
        "stretch": project_portfolio(current_value, cagr=CAGR_STRETCH).get(2035, 0),
    }


def calculate_required_cagr(current_value: float) -> float:
    """Find the CAGR required to reach $1M by Dec 31, 2035 from the current value.

    Uses binary search (60 iterations ≈ 15 significant digits of precision) over
    the range [0.1%, 80%].  The search converges on the rate where
    project_portfolio(2035) == GOAL_AMOUNT.

    Args:
        current_value: Current total portfolio value in USD.

    Returns:
        Required CAGR as a percentage (e.g., 17.3 means 17.3% annualized).
    """
    lo, hi = 0.1, 80.0
    for _ in range(60):  # 60 halvings → error < 80 / 2^60 ≈ 7e-17 %
        mid = (lo + hi) / 2
        if project_portfolio(current_value, cagr=mid).get(2035, 0) >= GOAL_AMOUNT:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2, 2)


def goal_progress(current_value: float) -> dict:
    """Summarize progress toward the $1M goal.

    Args:
        current_value: Current total portfolio value (stocks + cash).

    Returns:
        {
            "current_value":  float — portfolio value passed in,
            "goal":           int   — $1,000,000,
            "progress_pct":   float — percentage of goal reached,
            "gap":            int   — dollars still needed,
            "days_left":      int   — calendar days until Dec 31 2035,
            "years_left":     float — fractional years remaining,
            "projected_2035": int   — expected value in 2035 at CAGR_TARGET,
            "on_track":       bool  — True if projected_2035 >= GOAL_AMOUNT,
            "status_emoji":   str   — "🟢" or "🔴"
        }
    """
    progress_pct = (current_value / GOAL_AMOUNT) * 100
    gap          = GOAL_AMOUNT - current_value

    goal_date  = datetime.strptime("2035-12-31", "%Y-%m-%d")
    today      = datetime.now()
    days_left  = (goal_date - today).days
    years_left = round(days_left / 365.25, 2)

    projections      = project_portfolio(current_value, years=int(years_left) + 1)
    goal_year_value  = projections.get(2035, 0)
    on_track         = goal_year_value >= GOAL_AMOUNT

    return {
        "current_value":  current_value,
        "goal":           GOAL_AMOUNT,
        "progress_pct":   round(progress_pct, 1),
        "gap":            round(gap),
        "days_left":      days_left,
        "years_left":     years_left,
        "projected_2035": goal_year_value,
        "on_track":       on_track,
        "status_emoji":   "🟢" if on_track else "🔴",
    }


def remaining_contributions() -> dict:
    """Calculate contribution runway — how many months/dollars remain.

    Counts from CONTRIBUTION_START (Jan 2026) to CONTRIBUTION_END (Dec 2030)
    and compares against today to determine what's been paid and what's left.

    Returns:
        {
            "total_months":              int   — full contribution window in months,
            "months_done":               int   — months elapsed (including current),
            "months_remaining":          int   — months still to contribute,
            "contributed_so_far":        float — MONTHLY_CONTRIBUTION × months_done,
            "remaining_to_contribute":   float — MONTHLY_CONTRIBUTION × months_remaining,
            "total_planned":             float — total planned contributions over window
        }
    """
    today              = datetime.now()
    contribution_end   = datetime.strptime(CONTRIBUTION_END,   "%Y-%m-%d")
    contribution_start = datetime.strptime(CONTRIBUTION_START, "%Y-%m-%d")

    months_total = (
        (contribution_end.year  - contribution_start.year)  * 12 +
        (contribution_end.month - contribution_start.month) + 1
    )
    months_done = (
        (today.year  - contribution_start.year)  * 12 +
        (today.month - contribution_start.month) + 1  # current month counts
    )
    months_remaining = max(0, months_total - months_done)

    return {
        "total_months":            months_total,
        "months_done":             months_done,
        "months_remaining":        months_remaining,
        "contributed_so_far":      months_done      * MONTHLY_CONTRIBUTION,
        "remaining_to_contribute": months_remaining * MONTHLY_CONTRIBUTION,
        "total_planned":           months_total     * MONTHLY_CONTRIBUTION,
    }
