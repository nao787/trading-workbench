#!/usr/bin/env python3
"""Rolling walk-forward test (standard library only).

For each window: choose the best parameter set on the TRAIN days, trade it on the next TEST days with
those frozen parameters, then roll forward. Only the concatenated TEST trades count.

  python walk_forward.py data.csv --strat breakout --tf 5 --grid "n=10,20,40;sl=20,40;tp=40,80" \
         --train-days 120 --test-days 30 [--min-trades 15] [--out wf_trades.csv]

Same data/strategy/cost options as mtf_backtest.py. Selection is by net profit after costs on TRAIN."""
import sys, os, csv, argparse
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mtf_backtest import load, resample, signals, run, parse_grid, validate, write_trades
from audit import report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--strat", required=True); p.add_argument("--tf", type=int, default=5)
    p.add_argument("--grid", required=True); p.add_argument("--train-days", type=int, default=120)
    p.add_argument("--test-days", type=int, default=30); p.add_argument("--min-trades", type=int, default=15)
    p.add_argument("--tick", type=float, default=0.25); p.add_argument("--tickvalue", type=float, default=5.0)
    p.add_argument("--fee", type=float, default=1.0); p.add_argument("--slip", type=float, default=0.5)
    p.add_argument("--open", default="09:30"); p.add_argument("--flat", default="15:55")
    p.add_argument("--bar-time", choices=["start", "end"], default="start")
    p.add_argument("--dd", type=float, default=2000); p.add_argument("--target", type=float, default=3000)
    p.add_argument("--out"); a = p.parse_args()
    hm = lambda s: datetime.strptime(s, "%H:%M").time()
    b = resample(load(a.file, a.bar_time == "end"), a.tf); combos = parse_grid(a.grid, a.strat)
    for P in combos: validate(a.strat, P, a.tf, hm(a.open))
    sigs = []
    for P in combos:
        sp = {k: v for k, v in P.items() if k not in ("sl", "tp")}
        sigs.append(signals(a.strat, b, sp, hm(a.open)))
    dates = []; idx = {}
    for i, x in enumerate(b):
        d = x[0].date()
        if d not in idx: idx[d] = [i, i]; dates.append(d)
        idx[d][1] = i
    if len(dates) < a.train_days + a.test_days:
        raise SystemExit(f"Need at least {a.train_days + a.test_days} trading days, have {len(dates)}.")
    all_oos = []; w = 0; pos = 0
    while pos + a.train_days + a.test_days <= len(dates):
        tr0, tr1 = idx[dates[pos]][0], idx[dates[pos + a.train_days - 1]][1] + 1
        te0, te1 = idx[dates[pos + a.train_days]][0], idx[dates[pos + a.train_days + a.test_days - 1]][1] + 1
        best = None
        for P, sg in zip(combos, sigs):
            t = run(b[tr0:tr1], sg[tr0:tr1], P["sl"], P["tp"], a.tick, a.tickvalue, a.fee, a.slip, hm(a.flat), a.tf)
            if len(t) < a.min_trades: continue
            net = sum(x["pnl"] for x in t)
            if best is None or net > best[0]: best = (net, P, sg)
        w += 1
        if best is None:
            print(f"window {w}: no parameter set reached {a.min_trades} trades on train, skipped")
        else:
            net, P, sg = best
            t = run(b[te0:te1], sg[te0:te1], P["sl"], P["tp"], a.tick, a.tickvalue, a.fee, a.slip, hm(a.flat), a.tf)
            all_oos += t
            print(f"window {w}: train {dates[pos]}..{dates[pos+a.train_days-1]} best {P} train net {net:.0f} | test {dates[pos+a.train_days]}..{dates[pos+a.train_days+a.test_days-1]} net {sum(x['pnl'] for x in t):.0f} ({len(t)} trades)")
        pos += a.test_days
    print(f"\nConcatenated out-of-sample result ({w} windows, {len(combos)} parameter sets searched per window):")
    report([x["pnl"] for x in all_oos], 1, a.dd, a.target, label="[Walk-forward OOS] ")
    if a.out: write_trades(a.out, all_oos)


if __name__ == "__main__":
    main()
