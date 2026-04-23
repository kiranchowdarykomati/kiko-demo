\# Guardrail Rules — Pre-Flight Checklist



Claude MUST check ALL items before placing any order.

FAIL on any item = ABORT order and log reason.



\## Position Size

\[ ] Order value <= $1,000 (20% of portfolio)

\[ ] After order, total invested <= $4,000 (80% of portfolio)



\## Portfolio Health

\[ ] Current portfolio value >= $4,000

\[ ] Week-to-date loss < 8% ($400)

\[ ] Open positions after trade <= 4



\## Order Quality

\[ ] Order type = LIMIT (not market)

\[ ] Stop-loss level defined in this same session

\[ ] Stop is max 8% below entry price

\[ ] Target is min 2x the risk (risk:reward >= 1:2)



\## Sector Concentration

\[ ] Single sector exposure < 50% of portfolio



\## Timing

\[ ] This is the 9:35 AM execution window

\[ ] Midday scan may CLOSE positions only, not open



\## Paper Trading Gate

\[ ] PAPER MODE: ON until 8 consecutive profitable weeks

