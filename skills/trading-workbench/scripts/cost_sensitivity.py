#!/usr/bin/env python3
"""Cost sensitivity: at which fee / slippage does the strategy stop being profitable? (standard library only)

  python cost_sensitivity.py trades.csv --fee-used 4.0 --slip-used 1 --tickvalue 5 [--contracts 1]

trades.csv: unified trade file (needs entry_time, pnl). pnl must be NET of the costs you assumed in the backtest.
--fee-used    round-turn fee per contract that is already inside pnl (money).
--slip-used   slippage in ticks PER SIDE already inside pnl (so 2 x slip-used x tickvalue per round trip).
--tickvalue   money value of one tick for one contract (see references/contracts.csv).
--contracts   contracts traded per trade (default 1).
The script adds the assumed costs back to get a gross P&L per trade, then re-applies a grid of fees and
slippage values. It prints total net P&L per cell and the break-even slippage for each fee.
Limit: assumes every trade used the same number of contracts and paid exactly the costs you state; ignores that wider slippage can also change fills."""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trades"); p.add_argument("--fee-used", type=float, required=True)
    p.add_argument("--slip-used", type=float, required=True); p.add_argument("--tickvalue", type=float, required=True)
    p.add_argument("--contracts", type=int, default=1)
    p.add_argument("--fees", default="0,2,4,6,8"); p.add_argument("--slips", default="0,0.5,1,2,3")
    a = p.parse_args()
    if a.tickvalue <= 0 or a.contracts < 1: raise SystemExit("--tickvalue must be > 0 and --contracts >= 1")
    tr = read_trades(a.trades)
    if len(tr) < 2: raise SystemExit("Need at least 2 trades.")
    n = len(tr); c = a.contracts
    used = n * (a.fee_used * c + 2 * a.slip_used * a.tickvalue * c)
    gross = sum(t["pnl"] for t in tr) + used
    fees = [float(x) for x in a.fees.split(",")]; slips = [float(x) for x in a.slips.split(",")]
    print(f"{n} trades; gross P&L (costs added back): {gross:,.0f}; costs assumed in file: {used:,.0f}")
    print(f"Gross per trade: {gross / n:.2f} (per contract {gross / n / c:.2f})")
    print("\nTotal net P&L by round-turn fee (rows) and slippage ticks per side (columns):")
    print("fee\\slip " + "".join(f"{s:>10g}" for s in slips))
    for f in fees:
        row = [gross - n * (f * c + 2 * s * a.tickvalue * c) for s in slips]
        print(f"{f:>8g} " + "".join(f"{v:>10,.0f}" for v in row))
    print("\nBreak-even slippage (ticks per side) for each fee:")
    for f in fees:
        be = (gross / n / c - f) / (2 * a.tickvalue)
        print(f"  fee {f:g}: " + (f"{be:.2f} ticks" if be > 0 else "never profitable even with zero slippage"))
    be0 = (gross / n / c) / (2 * a.tickvalue)
    print(f"\nWith zero fee the edge survives up to {max(be0, 0):.2f} ticks slippage per side.")
    if gross <= 0: print("WARNING: gross P&L is not positive: no cost level makes this profitable.")
    print("A break-even below 1 tick per side on a liquid futures market is fragile: real fills are rarely better.")

if __name__ == "__main__": main()
