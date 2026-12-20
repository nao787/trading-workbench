#!/usr/bin/env python3
"""Compares LIVE (or sim/forward) trades with the backtest they came from (standard library only).

  python drift_check.py backtest_trades.csv live_trades.csv [--tick-cost 6] [--runs 3000]

Both files in the unified trade format (entry_time, pnl [, mfe, mae]). Flags:
  - trade frequency per trading day (missing or extra signals = technical fault or regime change)
  - mean P&L per trade: is live inside what the backtest distribution allows? (z-score, bootstrap range)
  - win rate vs backtest (binomial z)
  - live max drawdown vs the drawdown distribution of random backtest sequences of the same length
  - longest losing streak vs backtest
Status per metric: OK / WATCH / ALARM. Small live samples (<30 trades) are marked: judge nothing hard from them."""
import sys, os, math, random, argparse, statistics
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades


def max_dd(x):
    peak = c = d = 0.0
    for v in x: c += v; peak = max(peak, c); d = max(d, peak - c)
    return d


def streak(x):
    m = c = 0
    for v in x:
        c = c + 1 if v < 0 else 0; m = max(m, c)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("backtest"); ap.add_argument("live"); ap.add_argument("--runs", type=int, default=3000); ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    bt = read_trades(a.backtest); lv = read_trades(a.live)
    if len(bt) < 30: raise SystemExit("Backtest has fewer than 30 trades: no meaningful reference.")
    if len(lv) < 2: raise SystemExit("Need at least 2 live trades.")
    bp = [t["pnl"] for t in bt]; lp = [t["pnl"] for t in lv]
    rnd = random.Random(a.seed); n = len(lp)
    print(f"Backtest: {len(bp)} trades | Live: {n} trades" + ("   [SMALL SAMPLE: only gross faults are detectable]" if n < 30 else ""))
    # frequency
    bd = len({t["entry_time"].date() for t in bt}); ld = len({t["entry_time"].date() for t in lv})
    def weekdays(a, b):
        n = 0; d = a
        while d <= b:
            n += d.weekday() < 5; d += timedelta(days=1)
        return max(n, 1)
    bdays_total = weekdays(bt[0]["entry_time"].date(), bt[-1]["entry_time"].date())
    ldays_total = weekdays(lv[0]["entry_time"].date(), lv[-1]["entry_time"].date())
    brate = len(bt) / bdays_total; lrate = len(lv) / ldays_total
    ratio = lrate / brate if brate else float("inf")
    st = "OK" if 0.7 <= ratio <= 1.3 else ("WATCH" if 0.5 <= ratio <= 1.6 else "ALARM")
    print(f"[{st}] Trades per weekday: backtest {brate:.2f}, live {lrate:.2f} (ratio {ratio:.2f}). Off by more than 30% usually means a technical difference (session, data, missed orders).")
    # mean pnl
    bm = statistics.mean(bp); bs = statistics.pstdev(bp)
    lm = statistics.mean(lp)
    z = (lm - bm) / (bs / math.sqrt(n)) if bs else 0.0
    st = "OK" if z > -1.0 else ("WATCH" if z > -2.0 else "ALARM")
    print(f"[{st}] Mean P&L per trade: backtest {bm:.2f}, live {lm:.2f} (z = {z:+.2f}; below -2 = live clearly worse than the backtest allows). Slippage/fees live are the usual cause: compare per trade.")
    # win rate
    bw = sum(v > 0 for v in bp) / len(bp); lw = sum(v > 0 for v in lp) / n
    zw = (lw - bw) / math.sqrt(bw * (1 - bw) / n) if 0 < bw < 1 else 0.0
    st = "OK" if zw > -1.0 else ("WATCH" if zw > -2.0 else "ALARM")
    print(f"[{st}] Win rate: backtest {bw:.0%}, live {lw:.0%} (z = {zw:+.2f})")
    # drawdown
    ldd = max_dd(lp); dds = []
    for _ in range(a.runs): dds.append(max_dd(rnd.choices(bp, k=n)))
    dds.sort(); pct = sum(1 for d in dds if d <= ldd) / len(dds)
    st = "OK" if pct < 0.90 else ("WATCH" if pct < 0.97 else "ALARM")
    print(f"[{st}] Max drawdown over {n} trades: live {ldd:.0f}; backtest-like sequences: median {dds[len(dds)//2]:.0f}, 95th pct {dds[int(.95*len(dds))]:.0f}. Live is worse than {pct:.0%} of them.")
    # streak
    ls = streak(lp); ss = sorted(streak(rnd.choices(bp, k=n)) for _ in range(a.runs)); p = sum(1 for s in ss if s >= ls) / len(ss)
    st = "OK" if p > 0.10 else ("WATCH" if p > 0.03 else "ALARM")
    print(f"[{st}] Longest losing streak: live {ls}; share of backtest-like sequences with a streak this long or longer: {p:.0%}")
    print("\nIf any ALARM: pause size increases, compare 5 live trades against the backtest trade-by-trade (time, price, slippage), and re-check data/session settings before touching parameters.")


if __name__ == "__main__":
    main()
