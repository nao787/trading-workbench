#!/usr/bin/env python3
"""Robustness tests that ask: could this result be luck? (standard library only)

  python robustness.py perm    trades.csv bars.csv [--tick 0.25] [--tickvalue 5] [--cost 6] [--runs 2000]
  python robustness.py plateau data.csv --strat breakout --grid "n=10,20,40;sl=20,40;tp=40,80" [--tf 5] [...cost options as mtf_backtest]
  python robustness.py buckets trades.csv [--by hour|weekday|month] [--runs 2000]

perm     Random-entry null test. Each real trade is moved to a random other trading day at the SAME clock time,
         same side, same holding time (from the bars file); P&L = price change x side - cost. Repeats --runs times.
         p-value = share of random runs whose total P&L is >= the real total. Tests entry TIMING skill beyond market
         drift. Ignores your stops/targets (uses entry and hold time only) -> a rough null, not a proof.
         Needs: trades with entry_time, exit_time, side (+1/-1). bars.csv: minute bars (time,open,high,low,close).
plateau  Runs the grid on the full data and shows whether the best parameter set sits on a stable plateau (neighbours
         also profitable) or on an isolated spike. Reports: share of grid profitable, neighbour mean of the best,
         and the best-vs-median gap.
buckets  Profit by hour/weekday/month with a multiple-comparison correction: the best bucket among many is expected
         to look good by chance. p-value = share of random reshuffles whose best bucket mean is at least as good."""
import sys, os, argparse, random, bisect, statistics
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades


def cmd_perm(a):
    from mtf_backtest import load
    trades = read_trades(a.trades)
    if not trades or all(t["side"] == 0 for t in trades): raise SystemExit("Trades need a side column (+1/-1). Re-run import_trades.py with --map side=...")
    bars = load(a.bars, a.bar_time == "end")
    times = [b[0] for b in bars]; close = [b[4] for b in bars]
    days = sorted({t.date() for t in times})
    def px_at(ts):
        i = bisect.bisect_right(times, ts) - 1
        return close[i] if i >= 0 and (ts - times[i]) <= timedelta(minutes=15) else None
    real = sum(t["pnl"] for t in trades)
    spec = []
    for t in trades:
        hold = max((t["exit_time"] - t["entry_time"]).total_seconds(), 60)
        spec.append((t["entry_time"].time(), timedelta(seconds=hold), t["side"]))
    rnd = random.Random(a.seed); tot = []
    for _ in range(a.runs):
        s = 0.0; n = 0
        for clock, hold, side in spec:
            d = rnd.choice(days); ts = datetime.combine(d, clock)
            p0 = px_at(ts); p1 = px_at(ts + hold)
            if p0 is None or p1 is None: continue
            s += side * (p1 - p0) / a.tick * a.tickvalue - a.cost; n += 1
        if n >= 0.8 * len(spec): tot.append(s * len(spec) / n)
    if len(tot) < 50: raise SystemExit("Too few valid random runs: bars file does not cover the trade clock times.")
    tot.sort(); p = (1 + sum(1 for x in tot if x >= real)) / (1 + len(tot))
    print(f"Real total P&L {real:.0f} over {len(trades)} trades")
    print(f"Random-entry null ({len(tot)} runs): mean {statistics.mean(tot):.0f}, 5%..95% = {tot[int(.05*len(tot))]:.0f}..{tot[int(.95*len(tot))]:.0f}")
    print(f"p-value (share of random runs >= real): {p:.3f} -> " + ("real result is unusual versus random timing" if p < 0.05 else "NOT distinguishable from random timing on this test"))
    print("Caveat: stops/targets are ignored in the null, and one test is not proof. With many variants tried, divide the 5% bar by the number tried.")


def cmd_plateau(a):
    from mtf_backtest import load, resample, signals, run, parse_grid, validate
    hm = lambda s: datetime.strptime(s, "%H:%M").time()
    b = resample(load(a.file, a.bar_time == "end"), a.tf); combos = parse_grid(a.grid, a.strat); res = []
    for P in combos: validate(a.strat, P, a.tf, hm(a.open))
    for P in combos:
        sp = {k: v for k, v in P.items() if k not in ("sl", "tp")}
        tr = run(b, signals(a.strat, b, sp, hm(a.open)), P["sl"], P["tp"], a.tick, a.tickvalue, a.fee, a.slip, hm(a.flat), a.tf)
        res.append((sum(t["pnl"] for t in tr), len(tr), P))
    keys = [k for k in combos[0] if len({c[k] for c in combos}) > 1]
    vals = {k: sorted({c[k] for c in combos}) for k in keys}
    def neighbours(P):
        out = []
        for k in keys:
            i = vals[k].index(P[k])
            for j in (i - 1, i + 1):
                if 0 <= j < len(vals[k]):
                    q = dict(P); q[k] = vals[k][j]
                    out.append(next(r for r in res if r[2] == q))
        return out
    res_sorted = sorted(res, key=lambda r: -r[0]); best = res_sorted[0]
    nb = neighbours(best[2])
    if not nb: print("Single-value grid: no neighbours, no plateau verdict possible (give each parameter at least 3 values).")
    pos = sum(1 for r in res if r[0] > 0)
    print(f"{len(res)} parameter sets; {pos} profitable ({100*pos/len(res):.0f}%). Median net {statistics.median(r[0] for r in res):.0f}")
    print(f"Best: {best[2]} net {best[0]:.0f} ({best[1]} trades)")
    if nb:
        print(f"Its {len(nb)} direct neighbours: mean net {statistics.mean(r[0] for r in nb):.0f}, profitable {sum(1 for r in nb if r[0] > 0)}/{len(nb)}")
        stable = sum(1 for r in nb if r[0] > 0) >= max(1, int(0.75 * len(nb)))
        if best[0] <= 0: print("Verdict: no profitable setting in this grid, nothing to judge (the idea fails here, whatever the neighbours do)")
        else: print("Verdict: " + ("PLATEAU (neighbours hold up)" if stable else "SPIKE (neighbours are bad: likely overfit to this one setting)") + "  [caution: neighbouring settings are correlated by construction and on pure noise about half of a grid can be profitable: a plateau is necessary, not sufficient]")
    if len(keys) == 2:
        k1, k2 = keys; print(f"\nNet profit grid, rows {k1}, columns {k2} (other params as in best):")
        print("        " + " ".join(f"{v:>8g}" for v in vals[k2]))
        for v1 in vals[k1]:
            line = []
            for v2 in vals[k2]:
                q = dict(best[2]); q[k1] = v1; q[k2] = v2
                line.append(f"{next(r[0] for r in res if r[2] == q):8.0f}")
            print(f"{v1:>7g} " + " ".join(line))


def cmd_buckets(a):
    trades = read_trades(a.trades)
    key = {"hour": lambda t: t["entry_time"].hour, "weekday": lambda t: t["entry_time"].weekday(), "month": lambda t: t["entry_time"].month}[a.by]
    groups = {}
    for t in trades: groups.setdefault(key(t), []).append(t["pnl"])
    pnl = [t["pnl"] for t in trades]; keys = sorted(groups)
    print(f"{'bucket':>7} {'n':>5} {'mean/trade':>11} {'net':>9}")
    for k in keys:
        g = groups[k]; flag = "  (n<20: noise)" if len(g) < 20 else ""
        print(f"{k:>7} {len(g):>5} {sum(g)/len(g):>11.2f} {sum(g):>9.0f}{flag}")
    ok = [k for k in keys if len(groups[k]) >= 20]
    if len(ok) < 2: print("Not enough buckets with 20+ trades for a test."); return
    obs = max(sum(groups[k]) / len(groups[k]) for k in ok)
    sizes = [len(groups[k]) for k in ok]; rnd = random.Random(a.seed); hit = 0
    for _ in range(a.runs):
        s = pnl[:]; rnd.shuffle(s); i = 0; best = -1e18
        for n in sizes:
            best = max(best, sum(s[i:i + n]) / n); i += n
        if best >= obs: hit += 1
    pval = (hit + 1) / (a.runs + 1)   # +1 correction: p is never exactly 0
    print(f"\nBest bucket mean {obs:.2f}. Chance that the BEST of {len(ok)} buckets looks this good by luck alone: {pval:.3f}")
    print("-> " + ("could simply be the best of many; do not trade a time filter found this way without out-of-sample proof" if pval > 0.05 else "stands out even after accounting for picking the best bucket (still needs out-of-sample confirmation)"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("perm"); p.add_argument("trades"); p.add_argument("bars")
    p.add_argument("--tick", type=float, default=0.25); p.add_argument("--tickvalue", type=float, default=5.0)
    p.add_argument("--bar-time", choices=["start", "end"], default="start"); p.add_argument("--cost", type=float, default=6.0, help="round-turn fees+slippage per trade (money)"); p.add_argument("--runs", type=int, default=2000); p.add_argument("--seed", type=int, default=1)
    q = sub.add_parser("plateau"); q.add_argument("file"); q.add_argument("--strat", required=True); q.add_argument("--grid", required=True)
    q.add_argument("--tf", type=int, default=5); q.add_argument("--tick", type=float, default=0.25); q.add_argument("--tickvalue", type=float, default=5.0)
    q.add_argument("--fee", type=float, default=1.0); q.add_argument("--slip", type=float, default=0.5)
    q.add_argument("--open", default="09:30"); q.add_argument("--flat", default="15:55"); q.add_argument("--bar-time", choices=["start", "end"], default="start")
    r = sub.add_parser("buckets"); r.add_argument("trades"); r.add_argument("--by", choices=["hour", "weekday", "month"], default="hour")
    r.add_argument("--runs", type=int, default=2000); r.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    {"perm": cmd_perm, "plateau": cmd_plateau, "buckets": cmd_buckets}[a.cmd](a)


if __name__ == "__main__":
    main()
