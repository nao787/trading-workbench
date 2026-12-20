#!/usr/bin/env python3
"""Honesty check for a list of trades (standard library only).

  python audit.py trades.csv [--pnl COLUMN] [--tested N] [--dd 2000] [--target 3000] [--fee 0]

trades.csv: one row per trade, one column with profit/loss in money (pnl / profit / net).
--tested: how many variants/parameters/markets/timeframes were tried in total to find this
          result. Raises the significance bar (Bonferroni). Be honest; 1 only for a single
          pre-registered test.
Prints statistics, a verdict-ready summary, and returns them as a dict (see report())."""
import sys, os, math, random, argparse, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_rows, money


def max_drawdown(s):
    peak = cum = dd = 0.0
    for v in s:
        cum += v; peak = max(peak, cum); dd = max(dd, peak - cum)
    return dd


def report(x, tested=1, dd=2000.0, target=3000.0, label="", quiet=False, seed=1):
    """Statistics for a list of per-trade P&L values. Returns a dict."""
    n = len(x)
    if n < 2:
        if not quiet: print(f"{label}Too few trades ({n}).")
        return {"n": n}
    rnd = random.Random(seed)
    mu = sum(x) / n
    sd = math.sqrt(sum((v - mu) ** 2 for v in x) / (n - 1))
    t = mu / (sd / math.sqrt(n)) if sd else (math.inf if mu > 0 else (-math.inf if mu < 0 else 0.0))
    gross_win = sum(v for v in x if v > 0); gross_loss = -sum(v for v in x if v < 0)
    k = max(int(tested), 1)
    z = statistics.NormalDist().inv_cdf(1 - 0.025 / k); df = max(n - 1, 1)
    need = z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)   # Cornish-Fisher t quantile (small-sample correction)
    bs = sorted(sum(rnd.choices(x, k=n)) / n for _ in range(2000))
    h1, h2 = x[: n // 2], x[n // 2:]
    top5 = sorted(x, reverse=True)[:5]
    bust = hit = 0
    runs = 3000
    for _ in range(runs):
        s = rnd.sample(x, n); cum = peak = 0.0
        for v in s:
            cum += v; peak = max(peak, cum)
            if peak - cum >= dd: bust += 1; break
            if cum >= target: hit += 1; break
    r = dict(n=n, net=sum(x), mean=mu, t=t, t_needed=need, pf=(gross_win / gross_loss if gross_loss else float("inf")),
             max_dd=max_drawdown(x), ci_lo=bs[50], ci_hi=bs[1949], half1=sum(h1) / len(h1), half2=sum(h2) / len(h2),
             top5_share=(sum(top5) / sum(x) if sum(x) > 0 else None), hit=hit / runs, bust=bust / runs)
    if quiet: return r
    print(f"{label}Trades {n} | Net {sum(x):.0f} | per trade {mu:.2f} | win rate {100*sum(v>0 for v in x)/n:.0f}% | PF {r['pf']:.2f} | max drawdown {r['max_dd']:.0f}")
    print(f"t-value {t:.2f} | bar for {k} tested variant(s) (Bonferroni, 5%): {need:.2f} -> {'ABOVE bar' if t > need else ('SIGNIFICANTLY NEGATIVE: the rules lose money beyond chance' if t < -need else 'BELOW bar, could be chance')}")
    print(f"Bootstrap 95% range per trade: {r['ci_lo']:.2f} to {r['ci_hi']:.2f} ({'contains 0' if r['ci_lo'] <= 0 <= r['ci_hi'] else 'does not contain 0'})")
    print(f"Halves: {r['half1']:.2f} / {r['half2']:.2f} per trade ({'same sign' if (r['half1'] > 0) == (r['half2'] > 0) else 'SIGN FLIPS'})")
    if r["top5_share"] is not None:
        print(f"Best 5 trades = {100*r['top5_share']:.0f}% of net; without them: {sum(x)-sum(top5):.0f}")
    print(f"Prop sim, trade-shuffle (DD {dd:.0f}, target {target:.0f}, {runs} shuffles): target {100*r['hit']:.0f}% | bust {100*r['bust']:.0f}% | neither {100*(1-r['hit']-r['bust']):.0f}%  (see prop_sim.py for day-based, rule-accurate simulation)")
    if n < 100: print("WARNING: fewer than 100 trades, evidence is thin.")
    return r


def read_pnl(path, column=None, fee=0.0):
    rows = [r for r in read_rows(path) if any(c.strip() for c in r)]
    if len(rows) < 2: raise SystemExit(f"{path}: no data rows")
    head = [c.strip().lower() for c in rows[0]]
    if column:
        if column.lower() not in head: raise SystemExit(f"Column '{column}' not found. Columns: {head}")
        col = head.index(column.lower())
    else:
        col = next((head.index(k) for k in ("pnl", "net profit", "net_pnl", "profit", "net", "gewinn") if k in head), None)
        if col is None: col = next((i for i, c in enumerate(head) if any(k in c for k in ("pnl", "profit", "gewinn"))), None)
        if col is None: raise SystemExit(f"No P&L column found. Columns: {head}. Use --pnl COLUMN.")
    out = []; dropped = 0
    for r in rows[1:]:
        if len(r) > col and r[col].strip():
            try: out.append(money(r[col]) - fee)
            except ValueError: dropped += 1
    if dropped: print(f"WARNING: {dropped} value(s) in column '{head[col]}' could not be read as numbers and were skipped.")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--pnl"); p.add_argument("--tested", type=int, default=1)
    p.add_argument("--dd", type=float, default=2000); p.add_argument("--target", type=float, default=3000)
    p.add_argument("--fee", type=float, default=0.0, help="per-trade cost to subtract if pnl is gross")
    a = p.parse_args()
    report(read_pnl(a.file, a.pnl, a.fee), a.tested, a.dd, a.target)
