#!/usr/bin/env python3
"""Sanity checks for price data BEFORE any backtest (standard library only).

  python data_check.py data.csv [--max-gap-minutes 30] [--spike-pct 1.0] [--session-start 09:30]

Accepts bars (time,open,high,low,close[,volume]) or ticks (time,price[,size]). Reports:
  - unparsable rows, duplicate timestamps, out-of-order timestamps
  - OHLC contradictions (high<low, open/close outside range), zero/negative prices
  - weekend data, days with far fewer bars than usual
  - gaps inside the data larger than --max-gap-minutes (excluding the daily/weekend breaks)
  - price spikes (bar-to-bar move larger than --spike-pct percent, or > 8x typical)
  - time-of-day coverage: the clock time of each day's first bar. A shift of exactly 1 hour between
    periods usually means daylight-saving or timezone trouble in the export.
  - possible unadjusted contract rolls: big overnight jumps in roll months (Mar/Jun/Sep/Dec)
Each finding is a WARNING with examples; none changes the data. Exit code 1 if any BLOCKER was found."""
import sys, os, argparse, statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import ptime, price_table


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--max-gap-minutes", type=float, default=30)
    p.add_argument("--spike-pct", type=float, default=1.0)
    p.add_argument("--session-start", default=None)
    a = p.parse_args()
    head, rows = price_table(a.file)
    is_tick = "price" in head or "open" not in head
    ti = head.index("time") if "time" in head else (head.index("datetime") if "datetime" in head else 0)
    if is_tick: ix = [head.index("price") if "price" in head else 1] * 4
    else:
        try: ix = [head.index(c) for c in ("open", "high", "low", "close")]
        except ValueError: raise SystemExit(f"Need columns open,high,low,close (found {head}).")
    bad = 0; recs = []; blockers = 0
    for n, r in enumerate(rows, start=1):
        try:
            t = ptime(r[ti]); v = [float(r[i].replace(",", ".")) for i in ix]
            recs.append((t, *v))
        except (ValueError, IndexError): bad += 1
    print(f"{len(recs)} rows read ({'ticks' if is_tick else 'bars'}), {bad} unparsable, {recs[0][0] if recs else '-'} to {recs[-1][0] if recs else '-'}")
    if not recs: raise SystemExit("No usable rows.")
    if bad: print(f"WARNING: {bad} unparsable rows (header repeats, totals, bad numbers). Check the file.");
    if bad > len(recs) * 0.01: blockers += 1; print("BLOCKER: more than 1% of rows unparsable.")
    # order and duplicates
    ooo = sum(1 for i in range(1, len(recs)) if recs[i][0] < recs[i - 1][0])
    dup = sum(1 for i in range(1, len(recs)) if recs[i][0] == recs[i - 1][0]) if not is_tick else 0
    if ooo: blockers += 1; print(f"BLOCKER: {ooo} rows go back in time (not sorted). Example row index {next(i for i in range(1, len(recs)) if recs[i][0] < recs[i-1][0])}. Sort before use.")
    if dup: print(f"WARNING: {dup} duplicate bar timestamps (duplicated bars inflate trade counts).")
    # price sanity
    nonpos = sum(1 for r in recs if min(r[1:]) <= 0)
    if nonpos: blockers += 1; print(f"BLOCKER: {nonpos} rows with zero/negative prices.")
    if not is_tick:
        inc = [r for r in recs if r[2] < r[3] - 1e-12 or r[1] > r[2] + 1e-12 or r[1] < r[3] - 1e-12 or r[4] > r[2] + 1e-12 or r[4] < r[3] - 1e-12]
        if inc: blockers += 1; print(f"BLOCKER: {len(inc)} bars with inconsistent OHLC (high<low or open/close outside range). First: {inc[0][0]}")
    # weekends
    wk = [r for r in recs if r[0].weekday() >= 5]
    if wk: print(f"WARNING: {len(wk)} rows on Saturday/Sunday (first {wk[0][0]}). Some futures sessions open Sunday evening, otherwise check the timezone.")
    # per-day counts
    per_day = Counter(r[0].date() for r in recs)
    if len(per_day) >= 5:
        med = statistics.median(per_day.values())
        thin = sorted(d for d, c in per_day.items() if c < 0.5 * med)
        if thin: print(f"WARNING: {len(thin)} days with less than half the usual {med:.0f} rows (holidays/half days are normal; others may be missing data). Examples: {', '.join(str(d) for d in thin[:6])}")
    # gaps
    if not is_tick:
        gaps = []
        step = [(recs[i][0] - recs[i - 1][0]).total_seconds() for i in range(1, len(recs)) if recs[i][0].date() == recs[i - 1][0].date() and recs[i][0] > recs[i - 1][0]]
        typical = statistics.median(step) if step else 60
        lim = max(a.max_gap_minutes * 60, typical * 5)
        for i in range(1, len(recs)):
            if recs[i][0].date() == recs[i - 1][0].date():
                s = (recs[i][0] - recs[i - 1][0]).total_seconds()
                if s > lim: gaps.append((s, recs[i - 1][0]))
        if gaps and len(per_day) >= 5:   # a gap that starts at the same clock time on most days is a session break (e.g. 17:00-18:00 futures maintenance), not missing data
            cnt = Counter(g[1].strftime("%H:%M") for g in gaps)
            routine = {k for k, v in cnt.items() if v >= 0.6 * len(per_day)}
            if routine: print(f"NOTE: ignoring routine daily break(s) starting at {', '.join(sorted(routine))} (seen on most days).")
            gaps = [g for g in gaps if g[1].strftime("%H:%M") not in routine]
        if gaps:
            gaps.sort(reverse=True)
            print(f"WARNING: {len(gaps)} intraday gaps longer than {lim/60:.0f} min (typical step {typical:.0f}s). Largest: " + "; ".join(f"{g[1]} (+{g[0]/60:.0f} min)" for g in gaps[:4]))
    # spikes
    rets = [abs(recs[i][4] / recs[i - 1][4] - 1) * 100 for i in range(1, len(recs)) if recs[i][0].date() == recs[i - 1][0].date() and recs[i - 1][4] > 0]
    if rets:
        typ = statistics.median(rets) or 1e-9
        spikes = [(rets[i], recs[i + 1][0]) for i in range(len(rets)) if rets[i] > a.spike_pct and rets[i] > 8 * typ]
        if spikes:
            spikes.sort(reverse=True)
            print(f"WARNING: {len(spikes)} moves above {a.spike_pct}% and 8x typical (bad ticks or real news?). Largest: " + "; ".join(f"{t} {r:.2f}%" for r, t in spikes[:4]))
    # first-bar clock time per day
    first = {}
    for r in recs:
        d = r[0].date()
        if d not in first: first[d] = r[0]
    fc = Counter(t.strftime("%H:%M") for t in first.values())
    top = fc.most_common(4)
    print("First bar of the day, clock time (count): " + ", ".join(f"{k} ({v})" for k, v in top))
    hours = sorted({int(k[:2]) for k in fc})
    if len(top) >= 2:
        t1, t2 = (datetime.strptime(top[0][0], "%H:%M"), datetime.strptime(top[1][0], "%H:%M"))
        if abs((t1 - t2).total_seconds()) == 3600 and top[1][1] >= 3:
            ds = sorted(d for d, t in first.items() if t.strftime("%H:%M") == top[1][0])
            print(f"WARNING: first-bar time differs by exactly 1 hour between periods ({top[0][0]} vs {top[1][0]}, e.g. {ds[0]}..{ds[-1]}). Likely daylight-saving shift in the export: session filters (ORB, flat time) will be off for part of the data.")
    if a.session_start:
        ss = datetime.strptime(a.session_start, "%H:%M").time()
        late = sum(1 for t in first.values() if t.time() > ss)
        if late > 0.2 * len(first): print(f"WARNING: {late} of {len(first)} days start after {a.session_start}: check timezone vs your session assumption.")
    # roll jumps
    daily = {}
    for r in recs: daily.setdefault(r[0].date(), [r[1], r[4]])[1] = r[4]
    ds = sorted(daily)
    jumps = [(abs(daily[ds[i]][0] - daily[ds[i - 1]][1]) / daily[ds[i - 1]][1] * 100, ds[i]) for i in range(1, len(ds))]
    if len(jumps) > 20:
        med = statistics.median(j for j, _ in jumps) or 1e-9
        roll = [(j, d) for j, d in jumps if j > 6 * med and j > 0.3 and d.month in (3, 6, 9, 12)]
        if roll:
            roll.sort(reverse=True)
            print(f"WARNING: {len(roll)} large overnight jumps in roll months (Mar/Jun/Sep/Dec): " + "; ".join(f"{d} {j:.2f}%" for j, d in roll[:5]) + ". Possible unadjusted contract rolls (a roll gap booked as profit/loss). Use back-adjusted data or exclude roll days.")
    print("\nDone." + (" BLOCKERS found: fix before backtesting." if blockers else " No blockers."))
    sys.exit(1 if blockers else 0)


if __name__ == "__main__":
    main()
