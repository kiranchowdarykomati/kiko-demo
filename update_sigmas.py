"""
update_sigmas.py — Quarterly Volatility Recalibration
=======================================================
Standalone script (and importable module) that recalculates the BUY_LIMIT_SIGMAS
dict in config/settings.py from the past 2 years of historical daily price data.

WHY THIS EXISTS:
  Buy and sell limits are computed using the GBM formula:
      limit = price × exp(±GBM_Z × σ × √T)
  The σ (annualized historical volatility) for each ticker drifts over time as
  market regimes change.  A bull-market NVDA may have σ = 0.48; a post-correction
  NVDA may have σ = 0.60.  Stale sigmas mean stale limits.

HOW OFTEN TO RUN:
  - Automatically: routine_quarterly() fires on Jan 1, Apr 1, Jul 1, Oct 1.
  - Manually:      python update_sigmas.py   (runs from the project root)
  - Via Telegram:  /update_sigmas            (calls update_buy_limit_sigmas())

WHAT IT MODIFIES:
  config/settings.py — the BUY_LIMIT_SIGMAS block is replaced in-place using
  a regex substitution.  No other part of the file is touched.

RETURN VALUE (when imported):
  update_buy_limit_sigmas() returns (old_sigmas, new_volatilities) so that
  routine_quarterly() can call format_sigma_changes() without repeating the
  comparison logic.

VOLATILITY CALCULATION METHOD:
  1. Fetch 2 years of daily OHLCV from yfinance.
  2. Compute daily percentage returns: r_t = price_t / price_{t−1} − 1
  3. σ_daily = standard deviation of daily returns
  4. σ_annual = σ_daily × √252   (252 = typical US trading days per year)
"""

import re
from bot.prices import calculate_all_volatilities
from config.settings import BUY_LIMIT_SIGMAS


def format_sigma_changes(old_sigmas: dict, new_sigmas: dict, min_change_pct: float = 1.0) -> list:
    """Build a list of formatted change lines for tickers with meaningful vol shifts.

    Used by both update_buy_limit_sigmas() (terminal output) and routine_quarterly()
    (Telegram message) so the diff formatting lives in one place.

    A "meaningful" shift is defined as |change_pct| ≥ min_change_pct (default 1%).
    This filters out sub-1% noise from daily yfinance data variation.

    Args:
        old_sigmas:     {ticker: old_volatility} — snapshot taken before the update.
        new_sigmas:     {ticker: new_volatility} — freshly calculated values.
        min_change_pct: Minimum absolute percentage change to include in the output.

    Returns:
        List of Markdown-formatted strings, one per changed ticker, e.g.:
            ["`NVDA`: 0.45 → 0.48 ↗️ (+6.7%)", "`GLD`: 0.25 → 0.22 ↘️ (−12.0%)"]
        Returns an empty list when no ticker changed by min_change_pct or more.
    """
    lines = []
    for ticker in sorted(new_sigmas.keys()):
        old_vol    = old_sigmas.get(ticker, 0)
        new_vol    = new_sigmas[ticker]
        change_pct = ((new_vol - old_vol) / old_vol * 100) if old_vol > 0 else 0
        if abs(change_pct) >= min_change_pct:
            arrow = "↗️" if change_pct > 0 else "↘️" if change_pct < 0 else "➡️"
            lines.append(f"`{ticker}`: {old_vol:.2f} → {new_vol:.2f} {arrow} ({change_pct:+.1f}%)")
    return lines


def update_buy_limit_sigmas():
    """Calculate current annualized volatilities and rewrite BUY_LIMIT_SIGMAS in settings.py.

    Steps:
      1. Snapshot the current BUY_LIMIT_SIGMAS (for change comparison).
      2. Fetch 2 years of daily prices for each ticker via yfinance.
      3. Compute annualized historical volatility (σ_daily × √252).
      4. Filter out any tickers that returned σ = 0 (data error / delisting).
      5. Build a new BUY_LIMIT_SIGMAS block as a Python dict literal.
      6. Use regex substitution to replace the block in config/settings.py.
      7. Print a before/after comparison table to stdout.

    The regex pattern `BUY_LIMIT_SIGMAS = \\{[^}]*\\}` matches the entire dict
    block (single-level, no nested braces), which is why the dict must not contain
    nested structures.

    Args:
        None — operates on the tickers already in BUY_LIMIT_SIGMAS.

    Returns:
        (old_sigmas, new_volatilities) tuple:
          old_sigmas       — dict snapshot taken before any changes
          new_volatilities — {ticker: σ} for tickers with valid data (σ > 0)
        Returns (old_sigmas, {}) if no valid volatilities were calculated.
    """
    tickers    = list(BUY_LIMIT_SIGMAS.keys())
    old_sigmas = BUY_LIMIT_SIGMAS.copy()

    print(f"Calculating volatilities for {len(tickers)} tickers using 2-year historical data...")
    print("This may take a few minutes...")

    volatilities       = calculate_all_volatilities(tickers, period="2y")
    valid_volatilities = {k: v for k, v in volatilities.items() if v > 0}

    if not valid_volatilities:
        print("❌ No valid volatilities calculated. Check ticker symbols and internet connection.")
        return old_sigmas, {}

    print("\n📊 Calculated Volatilities:")
    print("-" * 40)
    for ticker, vol in sorted(valid_volatilities.items()):
        print(f"{ticker:6} | {vol * 100:5.1f}%")

    # Build a clean Python dict literal to replace the existing block in settings.py
    sigma_lines = ["BUY_LIMIT_SIGMAS = {"]
    for ticker in sorted(valid_volatilities.keys()):
        sigma_lines.append(f'    "{ticker}":  {valid_volatilities[ticker]:.2f},')
    sigma_lines.append("}")

    with open('config/settings.py', 'r', encoding='utf-8') as f:
        content = f.read()

    pattern     = r'BUY_LIMIT_SIGMAS = \{[^}]*\}'
    new_content = re.sub(pattern, "\n".join(sigma_lines), content, flags=re.DOTALL)

    with open('config/settings.py', 'w', encoding='utf-8') as f:
        f.write(new_content)

    print(f"\n✅ Updated BUY_LIMIT_SIGMAS in config/settings.py")
    print(f"   Processed {len(valid_volatilities)} tickers")
    print(f"   Skipped {len(tickers) - len(valid_volatilities)} tickers (no data)")

    print("\n📈 Volatility Changes:")
    print("-" * 40)
    # Strip Markdown backticks for terminal-friendly output
    for line in format_sigma_changes(old_sigmas, valid_volatilities, min_change_pct=0.0):
        print(line.replace("`", ""))

    return old_sigmas, valid_volatilities


if __name__ == "__main__":
    update_buy_limit_sigmas()
