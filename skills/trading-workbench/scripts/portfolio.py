#!/usr/bin/env python3
"""Combine several strategies/streams: correlation and combined drawdown (standard library only).

  python portfolio.py a.csv b.csv [c.csv ...] [--weights 1,1,0.5] [--daily-by exit|entry]

Each file: unified trade file (entry_time, exit_time, pnl). Daily P&L per stream, aligned on all trading days
(missing = 0). Prints: per-stream stats, daily correlation matrix, combined result, worst combined day, and how much
the combined max drawdown differs from the sum of the individual ones (diversification).
Drawdown is computed on DAILY closes, so intraday drawdown is understated. Weights multiply P&L (e.g. contract counts). Correlation is measured on days in which at least one stream traded."""
import sys, os, math, argparse, statistics
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades


def max_dd(x):
    peak = c = d = 0.0
    for v in x: c += v; peak = max(peak, c); d = max(d, peak - c)
    return d


def corr(a, b):
    if len(a) < 3: return float("nan")
    ma, mb = statistics.mean(a), statistics.mean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a)); sb = math.sqrt(sum((x - mb) ** 2 for x in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else float("nan")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--weights", default=""); ap.add_argument("--daily-by", choices=["exit", "entry"], default="exit")
    a = ap.parse_args()
    w = [float(x) for x in a.weights.split(",")] if a.weights else [1.0] * len(a.files)
    if len(w) != len(a.files): raise SystemExit("--weights needs one value per file")
    streams = []
    for f, wt in zip(a.files, w):
        d = defaultdict(float)
        for t in read_trades(f): d[(t["exit_time"] if a.daily_by == "exit" else t["entry_time"]).date()] += t["pnl"] * wt
        streams.append(d)
    days = sorted(set().union(*[set(s) for s in streams]))
    cols = [[s.get(d, 0.0) for d in days] for s in streams]
    names = [os.path.basename(f) for f in a.files]
    print(f"{len(days)} trading days with activity\n")
    print(f"{'stream':28} {'net':>9} {'max DD':>8} {'worst day':>10} {'best day':>9}")
    for nm, c in zip(names, cols): print(f"{nm[:28]:28} {sum(c):>9.0f} {max_dd(c):>8.0f} {min(c):>10.0f} {max(c):>9.0f}")
    comb = [sum(c[i] for c in cols) for i in range(len(days))]
    print(f"{'COMBINED':28} {sum(comb):>9.0f} {max_dd(comb):>8.0f} {min(comb):>10.0f} {max(comb):>9.0f}")
    sdd = sum(max_dd(c) for c in cols)
    print(f"\nCombined max drawdown {max_dd(comb):.0f} vs sum of individual {sdd:.0f} ({100*(1-max_dd(comb)/sdd):.0f}% diversification)" if sdd else "")
    if len(cols) > 1:
        print("\nDaily P&L correlation (below ~0.3 is a genuinely separate stream; near 1.0 = same risk twice):")
        print(" " * 28 + " ".join(f"{i+1:>6}" for i in range(len(cols))))
        for i, nm in enumerate(names): print(f"{(str(i+1)+' '+nm)[:28]:28} " + " ".join(f"{corr(cols[i], cols[j]):>6.2f}" for j in range(len(cols))))
    lose = sorted(range(len(days)), key=lambda i: comb[i])[:3]
    print("\nThree worst combined days: " + "; ".join(f"{days[i]} {comb[i]:.0f}" for i in lose))
    if len(days) < 60: print("NOTE: fewer than 60 shared days: correlations are unreliable.")


if __name__ == "__main__":
    main()
