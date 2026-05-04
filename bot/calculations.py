# bot/calculations.py
# Portfolio math — allocations, CAGR, projections

import math
from datetime import datetime, date
from config.settings import (
    GOAL_AMOUNT, REQUIRED_CAGR, MONTHLY_CONTRIBUTION,
    CONTRIBUTION_END, OPTIMAL_ALLOCATIONS, REBALANCE_TRIGGER_PCT,
    BASELINE_VALUE, CONTRIBUTION_START, CAGR_FLOOR, CAGR_TARGET, CAGR_STRETCH,
    GBM_HORIZON, GBM_Z
)

def calculate_gbm_limits(prices: dict, buy_sigmas: dict, sell_sigmas: dict) -> tuple:
    """Compute buy/sell limits from live prices using GBM 51% touch probability."""
    sqrt_T = math.sqrt(GBM_HORIZON)
    buy_limits = {}
    for ticker, sigma in buy_sigmas.items():
        price = prices.get(ticker, 0)
        if price > 0:
            buy_limits[ticker] = round(price * math.exp(-GBM_Z * sigma * sqrt_T), 2)
    sell_limits = {}
    for ticker, sigma in sell_sigmas.items():
        price = prices.get(ticker, 0)
        if price > 0:
            sell_limits[ticker] = round(price * math.exp(GBM_Z * sigma * sqrt_T), 2)
    return buy_limits, sell_limits


def calculate_allocations(holdings: dict, total_value: float) -> dict:
    """
    Calculate current vs target allocations.
    holdings = {ticker: {"shares": x, "price": y, "value": z}}
    Returns dict with allocation analysis per ticker.
    """
    results = {}

    for ticker, data in holdings.items():
        value = data.get("value", 0)
        current_pct = (value / total_value * 100) if total_value > 0 else 0
        target_pct = OPTIMAL_ALLOCATIONS.get(ticker, 0)
        diff = current_pct - target_pct

        if abs(diff) >= REBALANCE_TRIGGER_PCT:
            if diff > 0:
                action = "🔴 TRIM"
            else:
                action = "🔴 ADD"
        elif abs(diff) >= 2:
            if diff > 0:
                action = "⚠️ Trim"
            else:
                action = "🟡 Add"
        else:
            action = "✅ Hold"

        results[ticker] = {
            "value": value,
            "current_pct": round(current_pct, 1),
            "target_pct": target_pct,
            "diff": round(diff, 1),
            "action": action,
            "dollar_diff": round((diff / 100) * total_value, 0)
        }

    return results

def calculate_cagr(
    start_value: float,
    current_value: float,
    start_date: str,
    end_date: str = None
) -> float:
    """Calculate actual CAGR between two dates."""
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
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
    """
    Project portfolio value year by year.
    Returns dict of {year: projected_value}
    """
    if cagr is None:
        cagr = REQUIRED_CAGR

    rate = cagr / 100
    monthly_rate = rate / 12

    contribution_end = datetime.strptime(CONTRIBUTION_END, "%Y-%m-%d")
    current_year = datetime.now().year
    today = datetime.now()
    end_of_2026 = datetime(2026, 12, 31)
    contribution_start = datetime.strptime(CONTRIBUTION_START, "%Y-%m-%d")

    projections = {}
    value = current_value

    # Handle partial 2026 first (May-Dec remaining)
    if current_year == 2026 and today < end_of_2026:
        # Calculate remaining months in 2026
        days_remaining = (end_of_2026 - today).days
        months_remaining_2026 = max(1, round(days_remaining / 30.44))

        # Grow for remaining months of 2026
        value = value * ((1 + monthly_rate) ** months_remaining_2026)

        # Add contributions for remaining 2026 months
        if end_of_2026 <= contribution_end:
            fv_contrib_2026 = MONTHLY_CONTRIBUTION * (
                ((1 + monthly_rate) ** months_remaining_2026 - 1) / monthly_rate
            )
            value += fv_contrib_2026

        projections[2026] = round(value)

    # Now project full years 2027 onward
    for year_offset in range(1, years + 1):
        proj_year = current_year + year_offset
        if proj_year <= 2026:
            continue

        # Monthly compounding with contributions
        months_of_contributions = 0
        if datetime(proj_year, 1, 1) <= contribution_end:
            if datetime(proj_year, 12, 31) <= contribution_end:
                months_of_contributions = 12
            else:
                months_of_contributions = contribution_end.month

        # Compound current value for full year
        value = value * (1 + rate)

        # Add future value of monthly contributions this year
        if months_of_contributions > 0:
            fv_contributions = MONTHLY_CONTRIBUTION * (
                ((1 + monthly_rate) ** months_of_contributions - 1) / monthly_rate
            )
            value += fv_contributions

        projections[proj_year] = round(value)

    return projections


def get_tiered_projections(current_value: float) -> dict:
    """Returns 2035 projected values for floor, target, and stretch CAGR tiers."""
    return {
        "floor":   project_portfolio(current_value, cagr=CAGR_FLOOR).get(2035, 0),
        "target":  project_portfolio(current_value, cagr=CAGR_TARGET).get(2035, 0),
        "stretch": project_portfolio(current_value, cagr=CAGR_STRETCH).get(2035, 0),
    }

def calculate_required_cagr(current_value: float) -> float:
    """Binary search for the CAGR needed to reach $1M by 2035 from current value."""
    lo, hi = 0.1, 80.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if project_portfolio(current_value, cagr=mid).get(2035, 0) >= GOAL_AMOUNT:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2, 2)

def goal_progress(current_value: float) -> dict:
    """Calculate progress toward $1M goal."""
    progress_pct = (current_value / GOAL_AMOUNT) * 100
    gap = GOAL_AMOUNT - current_value

    # Days to goal date
    goal_date = datetime.strptime("2035-12-31", "%Y-%m-%d")
    today = datetime.now()
    days_left = (goal_date - today).days
    years_left = round(days_left / 365.25, 2)

    # On track check
    projections = project_portfolio(current_value, years=int(years_left) + 1)
    goal_year_value = projections.get(2035, 0)
    on_track = goal_year_value >= GOAL_AMOUNT

    return {
        "current_value": current_value,
        "goal": GOAL_AMOUNT,
        "progress_pct": round(progress_pct, 1),
        "gap": round(gap),
        "days_left": days_left,
        "years_left": years_left,
        "projected_2035": goal_year_value,
        "on_track": on_track,
        "status_emoji": "🟢" if on_track else "🔴"
    }

def remaining_contributions() -> dict:
    """Calculate how much is left to contribute."""
    today = datetime.now()
    contribution_end = datetime.strptime(CONTRIBUTION_END, "%Y-%m-%d")
    contribution_start = datetime.strptime(CONTRIBUTION_START, "%Y-%m-%d")

    months_total = (
        (contribution_end.year - contribution_start.year) * 12 +
        (contribution_end.month - contribution_start.month) + 1
    )
    months_done = (
        (today.year - contribution_start.year) * 12 +
        (today.month - contribution_start.month) + 1  # Include current month
    )
    months_remaining = max(0, months_total - months_done)

    return {
        "total_months": months_total,
        "months_done": months_done,
        "months_remaining": months_remaining,
        "contributed_so_far": months_done * MONTHLY_CONTRIBUTION,
        "remaining_to_contribute": months_remaining * MONTHLY_CONTRIBUTION,
        "total_planned": months_total * MONTHLY_CONTRIBUTION
    }
