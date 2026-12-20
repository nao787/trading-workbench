# Prop-firm concepts (firm-independent)

Specific numbers live in `../propfirms/*.json` with sources and dates. Rules change often: before a purchase, re-read the firm's official page.

| Rule | Meaning | Effect on strategy |
|---|---|---|
| Trailing drawdown, intraday | loss line follows the highest equity INCLUDING floating profit | trades that run far into profit and come back can kill the account |
| Trailing drawdown, end-of-day | line moves only with closing balance | tolerant of intraday swings |
| Static drawdown | fixed line | simple to plan |
| Lock / stop-trailing level | trailing stops rising at some level (often the start balance) | after the lock the buffer no longer shrinks |
| Daily loss limit | hard or soft daily cap | bots need their own daily stop below it |
| Profit target | amount to pass the evaluation | estimate the pass probability by simulation |
| Consistency rule | best day may be at most X% of total profit | rare big days fail it; cap daily profit |
| Minimum trading days / profitable days | | payout blocked if too few |
| Contract limits / scaling | size grows with buffer | plan micro entry |
| Payout rules/caps/lifetime limits | | compute expected value per account |
| News / flat-by-time rules | | session filter in code |
| Automation, copy-trading, HFT rules | many firms limit or forbid | read the terms before running bots/copiers |

## Calculations to always do
1. Bust and pass probability with `prop_sim.py` using the plan's real rules (day-resampling, MFE/MAE for intraday trailing).
2. Expected value per account: P(payout) x expected payout - fees x attempts (include resets/monthly fees).
3. Copying one strategy to N accounts = one risk, not N independent chances (correlation 1).
4. Several bots on one account: sum open positions and daily losses against the single limit.

## Rules of thumb (opinion, label as such)
- Size so the typical worst day is below 25-30% of the drawdown buffer.
- Start with micros; scale after the buffer is built.
- Daily target on realised P&L.
- If the plan has a consistency rule, build a daily profit cap into the strategy.
