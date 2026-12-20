#!/usr/bin/env python3
"""Position sizing against a drawdown buffer (standard library only).

  python position_size.py --buffer 2000 --stop-ticks 40 --tick-value 5 [--risk-pct 5] [--worst-day 600] [--max-contracts 10]

Contracts such that ONE full stop-out costs risk-pct of the remaining drawdown buffer (default 5%),
and (optionally) that a typical worst day (e.g. from your backtest, N losing trades in a row) stays
below a fraction of the buffer. Prints the binding limit. Not advice: a calculator."""
import argparse, math

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--buffer", type=float, required=True, help="distance to the drawdown line right now (money)")
p.add_argument("--stop-ticks", type=float, required=True); p.add_argument("--tick-value", type=float, required=True, help="money per tick per contract")
p.add_argument("--round-turn-cost", type=float, default=0.0, help="fees+slippage per contract round turn (money)")
p.add_argument("--risk-pct", type=float, default=5.0); p.add_argument("--worst-day", type=float, default=0.0,
               help="worst day P&L per ONE contract from your backtest (money, positive number = loss)")
p.add_argument("--worst-day-frac", type=float, default=0.30, help="allowed share of buffer for a worst day")
p.add_argument("--max-contracts", type=int, default=0)
a = p.parse_args()
per_trade = a.stop_ticks * a.tick_value + a.round_turn_cost
c1 = math.floor(a.buffer * a.risk_pct / 100 / per_trade) if per_trade else 0
lims = {f"{a.risk_pct:g}% of buffer per stop-out": c1}
if a.worst_day > 0: lims[f"worst day <= {a.worst_day_frac:.0%} of buffer"] = math.floor(a.buffer * a.worst_day_frac / a.worst_day)
if a.max_contracts: lims["firm/plan contract cap"] = a.max_contracts
c = max(min(lims.values()), 0)
print(f"Loss of one full stop per contract: {per_trade:.2f}")
for k, v in lims.items(): print(f"  {k}: {v} contract(s)")
print(f"=> {c} contract(s)" + (" (cannot size even 1 contract within the limits: use micros, tighter stop or wait)" if c == 0 else ""))
