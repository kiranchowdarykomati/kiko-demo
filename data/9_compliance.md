# 9_compliance.md
# Trading Compliance & Restrictions

**Last Updated:** April 24, 2026
**Employer:** Finance Company
**Rule Type:** Short Swing Profit / Restricted Trading

---

## The Rule

```
PER TICKER — BOTH DIRECTIONS:

BUY stock today:
→ Cannot SELL same stock for 30 calendar days

SELL stock today:
→ Cannot BUY same stock for 30 calendar days

Restriction is PER TICKER ONLY:
→ Other tickers completely unaffected
→ Can sell Stock B same day you buy Stock A

ETFs are EXEMPT:
→ GLD, SIVR — trade freely, no restrictions
→ Any ETF can be bought/sold same day
```

---

## Active Restrictions

```
✅ No active restrictions as of April 24, 2026

All positions cleared their 30-day windows:
Last TSM buy: Mar 19 → Cleared Apr 18 ✅
Last VRT buy: Mar 3  → Cleared Apr 2 ✅
Last ISRG buy: Mar 6 → Cleared Apr 5 ✅
```

---

## ETF Exempt List

| Ticker | Type | Restriction |
|--------|------|------------|
| GLD | SPDR Gold ETF | ✅ Exempt — trade freely |
| SIVR | Silver ETF | ✅ Exempt — trade freely |

*Add any new ETF positions here*

---

## Restriction Tracker

### Template When New Trade Occurs:
```
When you execute a trade, add row:

| Ticker | Action | Date | Restricted Until | Cleared |
|--------|--------|------|-----------------|---------|
| NVDA | BUY | Apr 24 | May 24 2026 | ⏳ |
```

---

## Restriction History
| MSFT | BUY | 2026-06-15 | 2026-07-15 | ⏳ Active |
| MPLX | BUY | 2026-06-12 | 2026-07-12 | ⏳ Active |

| Ticker | Action | Trade Date | Restriction Lifted | Status |
|--------|--------|-----------|-------------------|--------|
| MRVL | BUY | Feb 23, 2026 | Mar 25, 2026 | ✅ Cleared |
| BRK.B | BUY | Feb 25, 2026 | Mar 27, 2026 | ✅ Cleared |
| AMZN | BUY | Feb 26, 2026 | Mar 28, 2026 | ✅ Cleared |
| VRT | BUY | Mar 3, 2026 | Apr 2, 2026 | ✅ Cleared |
| ISRG | BUY | Mar 6, 2026 | Apr 5, 2026 | ✅ Cleared |
| TSM | BUY | Mar 19, 2026 | Apr 18, 2026 | ✅ Cleared |
| SIVR | SELL | Apr 2026 | N/A (ETF exempt) | ✅ N/A |

---

## Compliance Checklist — Before Every Trade

```
□ Is this an ETF? (GLD, SIVR)
  YES → No restriction, trade freely
  NO  → Continue checklist

□ Have I traded this SAME ticker
  in the last 30 calendar days?
  YES → BLOCKED — check unlock date
  NO  → Clear to trade

□ After trading, log in restriction tracker
  with 30-day unlock date

□ Other tickers in portfolio?
  All completely unaffected ✅
```

---

## Bot Compliance Logic

```python
# Pseudocode for bot compliance check

ETF_LIST = ['GLD', 'SIVR']
RESTRICTION_DAYS = 30

def check_clearance(ticker, trade_log):

    # Step 1: ETF check
    if ticker in ETF_LIST:
        return "✅ ETF — No restriction applies"

    # Step 2: Find last trade for this ticker
    last_trade = get_last_trade(ticker, trade_log)

    if not last_trade:
        return "✅ No prior trades — Clear to trade"

    # Step 3: Calculate days since last trade
    days_since = (today - last_trade.date).days

    # Step 4: Check 30-day window
    if days_since < RESTRICTION_DAYS:
        unlock = last_trade.date + timedelta(days=30)
        days_left = RESTRICTION_DAYS - days_since
        return f"⛔ RESTRICTED until {unlock} ({days_left} days left)"

    return "✅ Clear to trade"
```

---

## Important Notes

```
1. Restriction applies BOTH directions:
   Buy then sell = 30 days
   Sell then buy = 30 days

2. Only affects SAME ticker:
   Can sell MSFT same day you buy NVDA
   Completely independent per stock

3. ETFs always free:
   GLD and SIVR have zero restrictions
   Trade anytime, any direction

4. Calendar days not trading days:
   30 calendar days (not business days)

5. Bot will block restricted trades:
   Automatic compliance check
   before every /trade command
   Cannot override without manual flag
```
