#!/usr/bin/env python3
"""Deflated Sharpe Ratio (Bailey & Lopez de Prado): is the Sharpe still significant after many trials? (stdlib only)

  python deflated_sharpe.py returns.csv --trials 50 [--pnl COLUMN] [--daily] [--sr-var V]

returns.csv: one row per period with a profit column (trade file, or use --daily to sum trades per day first;
daily is the better unit when trades overlap or cluster).
--trials   how many strategy variants you tried to find this one (be honest; >=1).
--sr-var   variance of Sharpe estimates across your trials (per-period units). Default: 1/(T-1), the value under
           "no edge" for independent returns. If you kept the Sharpe of every variant, pass their variance instead.
Output: per-period Sharpe, skew, kurtosis, expected best Sharpe from luck (SR0), PSR vs 0, and DSR.
DSR is a probability-style score (under the paper's assumptions: independent periods, trials with equal Sharpe variance) that the true Sharpe exceeds what the best of N lucky trials would show. For correlated parameter sweeps the default variance is too large, so the result is conservative. Weekdays without trades count as 0 in --daily mode.
Rule of thumb: DSR below 0.95 means the result is not distinguishable from luck at this number of trials.
Limits: assumes roughly independent periods; kurtosis/skew come from the same sample; it cannot know trials you forgot."""
import sys, os, math, argparse, statistics
from statistics import NormalDist
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades

N = NormalDist()
EULER = 0.5772156649015329


def moments(x):
    n = len(x); m = sum(x) / n
    s2 = sum((v - m) ** 2 for v in x) / n
    s = math.sqrt(s2)
    if s == 0: return m, 0.0, 0.0, 3.0
    return m, s, sum(((v - m) / s) ** 3 for v in x) / n, sum(((v - m) / s) ** 4 for v in x) / n


def dsr(x, trials=1, sr_var=None):
    T = len(x)
    if T < 5: raise ValueError("need at least 5 periods")
    m, s, g3, g4 = moments(x)
    if s == 0: raise ValueError("zero variance")
    sr = m / s
    v = sr_var if sr_var is not None else 1.0 / (T - 1)
    if trials <= 1: sr0 = 0.0
    else: sr0 = math.sqrt(v) * ((1 - EULER) * N.inv_cdf(1 - 1 / trials) + EULER * N.inv_cdf(1 - 1 / (trials * math.e)))
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr * sr
    if den <= 0: raise ValueError("Sharpe-estimator variance not positive (extreme skew); sample unusable")
    z = lambda ref: (sr - ref) * math.sqrt(T - 1) / math.sqrt(den)
    return dict(T=T, sr=sr, skew=g3, kurt=g4, sr0=sr0, psr=N.cdf(z(0.0)), dsr=N.cdf(z(sr0)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--trials", type=int, default=1); p.add_argument("--daily", action="store_true")
    p.add_argument("--sr-var", type=float, default=None)
    a = p.parse_args()
    if a.trials < 1: raise SystemExit("--trials must be >= 1")
    tr = read_trades(a.file)
    if a.daily:
        d = {}
        for t in tr: d[t["exit_time"].date()] = d.get(t["exit_time"].date(), 0.0) + t["pnl"]
        from datetime import timedelta
        k0, k1 = min(d), max(d); allp = [k0 + timedelta(days=i) for i in range((k1 - k0).days + 1)]
        x = [d.get(k, 0.0) for k in allp if k.weekday() < 5 or k in d]   # weekdays without trades count as 0
    else: x = [t["pnl"] for t in tr]
    try: r = dsr(x, a.trials, a.sr_var)
    except ValueError as e: raise SystemExit(f"Cannot compute: {e}")
    unit = "day" if a.daily else "trade"
    print(f"{r['T']} {unit}s; Sharpe per {unit}: {r['sr']:.4f} (annualised is not meaningful here); skew {r['skew']:.2f}; kurtosis {r['kurt']:.2f}")
    print(f"Expected best Sharpe from luck among {a.trials} trials (SR0): {r['sr0']:.4f}")
    print(f"PSR (true Sharpe > 0): {r['psr']:.3f}")
    print(f"DSR (true Sharpe > SR0): {r['dsr']:.3f}")
    if r["dsr"] >= 0.95: print("Verdict: survives the multiple-testing correction at 95% (still not proof: check robustness and out-of-sample).")
    elif r["dsr"] >= 0.80: print("Verdict: unclear. Possible edge, but not clear of luck at this number of trials.")
    else: print("Verdict: not distinguishable from luck at this number of trials.")

if __name__ == "__main__": main()
