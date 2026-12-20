# Journal and review

Log every trade (live or sim) in `journal_template.csv` columns: date, time, market, strategy, side, entry, stop, target, exit, pnl, fees, slippage_ticks, mfe, mae, signal_reason, followed_rules (y/n), notes.

Weekly review questions
1. Trades vs expected count? Missed/extra signals and why?
2. Slippage per trade vs backtest assumption?
3. Rule breaks (followed_rules = n): how much did they cost?
4. MFE vs exit: are targets too small or stops too wide?
5. Which hour/weekday/setup contributed? (Beware tiny samples: do not retune on 10 trades.)
Monthly: re-run `audit.py` on live trades only; compare to backtest bootstrap range.
