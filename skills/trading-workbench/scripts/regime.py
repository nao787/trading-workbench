#!/usr/bin/env python3
"""Regime split: how does the strategy behave in calm vs wild and trending vs choppy markets? (stdlib only)

  python regime.py trades.csv bars.csv [--lookback 20] [--bar-time start|end]

bars.csv: intraday bars (time,open,high,low,close). For every trading day the regime is computed ONLY from days
BEFORE it (no look-ahead):
  volatility: average daily range of the last --lookback days vs the median of all earlier days -> low / normal / high
              (the first 60 days have no baseline and are skipped)
  trend:      efficiency ratio of daily closes over --lookback days |net change| / sum |daily changes| -> choppy / mixed / trending
Days are session days: bar times are shifted by --session-shift hours (default 6) so Sunday-evening bars join Monday. Bars and trades must use the same time zone and session definition; set --session-shift 0 for day-session data. Each trade is assigned the regime of its entry day. Output per bucket: trades, total, mean, t-value.
Small buckets (<30 trades) are marked: do not trust them. Splitting always creates chance differences; a regime is only
interesting if it was decided BEFORE looking at results or if it replicates on another market or period."""
import sys, os, argparse, statistics, math
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades


def tval(x):
    if len(x) < 3: return float("nan")
    s = statistics.stdev(x)
    return float("inf") if s == 0 and statistics.mean(x) > 0 else (statistics.mean(x) / (s / math.sqrt(len(x))) if s else float("nan"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trades"); p.add_argument("bars"); p.add_argument("--lookback", type=int, default=20)
    p.add_argument("--session-shift", type=float, default=6.0, help="hours added to bar times before taking the date, so an evening session start (e.g. 18:00 Globex) belongs to the next trading day (default 6)")
    p.add_argument("--bar-time", choices=["start", "end"], default="start")
    a = p.parse_args()
    from mtf_backtest import load
    bars = load(a.bars, a.bar_time == "end")
    day = {}
    for b in bars:
        d = (b[0] + timedelta(hours=a.session_shift)).date(); r = day.setdefault(d, [b[2], b[3], b[4]])
        r[0] = max(r[0], b[2]); r[1] = min(r[1], b[3]); r[2] = b[4]
    ds = sorted(day); rng = [day[d][0] - day[d][1] for d in ds]; cl = [day[d][2] for d in ds]
    L = a.lookback; reg = {}
    for i in range(60, len(ds)):
        if i < L + 1: continue
        base = statistics.median(rng[:i]); cur = statistics.mean(rng[i - L:i])
        v = "low-vol" if cur < 0.8 * base else ("high-vol" if cur > 1.25 * base else "normal-vol")
        net = abs(cl[i - 1] - cl[i - 1 - L]); path = sum(abs(cl[j] - cl[j - 1]) for j in range(i - L, i))
        er = net / path if path else 0
        tr_ = "choppy" if er < 0.15 else ("trending" if er > 0.35 else "mixed")
        reg[ds[i]] = (v, tr_)
    trades = read_trades(a.trades); buckets = {}; skipped = 0
    for t in trades:
        r = reg.get((t["entry_time"] + timedelta(hours=a.session_shift)).date())
        if r is None: skipped += 1; continue
        for k in r: buckets.setdefault(k, []).append(t["pnl"])
    print(f"{len(trades)} trades, {skipped} without regime (too early or no bars). Thresholds: vol <0.8x / >1.25x baseline; trend ER <0.15 / >0.35.")
    print(f"{'regime':<12}{'trades':>7}{'total':>11}{'mean':>9}{'t':>7}")
    for k in sorted(buckets):
        x = buckets[k]; flag = "  (small sample)" if len(x) < 30 else ""
        print(f"{k:<12}{len(x):>7}{sum(x):>11,.0f}{statistics.mean(x):>9.2f}{tval(x):>7.2f}{flag}")
    print("Reminder: several overlapping buckets were looked at; one looking good by chance is expected. Do not filter live on this without a second data set.")

if __name__ == "__main__": main()
