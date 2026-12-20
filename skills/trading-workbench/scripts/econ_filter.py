#!/usr/bin/env python3
"""Economic-event filter test: do trades near scheduled events behave differently? (stdlib only)

  python econ_filter.py trades.csv events.csv [--before 30] [--after 30]

events.csv: columns date,time,name (time in the SAME time zone as your trades; header required; see events_template.csv).
You supply the events: this tool ships no calendar because dates must come from an official source
(e.g. the Federal Reserve / BLS / exchange calendars) and change every year.
A trade is 'near event' if its holding period [entry, exit] overlaps [event - before, event + after] minutes.
Output: near vs away: trades, total, mean, t. Then a verdict on whether skipping near-event trades would have helped.
Limits: a filter chosen after looking at results is a tested variant (count it in --tested of audit.py); the near group is
often small."""
import sys, os, argparse, statistics, math
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_trades, read_rows, ptime


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trades"); p.add_argument("events"); p.add_argument("--before", type=int, default=30); p.add_argument("--after", type=int, default=30)
    a = p.parse_args()
    rows = read_rows(a.events)
    if not rows: raise SystemExit("events file is empty.")
    h = [c.strip().lower() for c in rows[0]]
    if "date" not in h or "time" not in h: raise SystemExit("events.csv needs columns date,time[,name]")
    di, ti = h.index("date"), h.index("time"); ev = []
    for r in rows[1:]:
        if len(r) <= max(di, ti) or not r[di].strip(): continue
        if not r[ti].strip(): print("Skipped event without a time:", r); continue
        try: ev.append(ptime(r[di].strip() + " " + r[ti].strip()))
        except ValueError: print("Skipped unreadable event row:", r)
    if not ev: raise SystemExit("No events read.")
    tr = read_trades(a.trades); near, away = [], []
    for t in tr:
        hit = any(t["entry_time"] <= e + timedelta(minutes=a.after) and t["exit_time"] >= e - timedelta(minutes=a.before) for e in ev)
        (near if hit else away).append(t["pnl"])
    def line(n, x):
        if len(x) < 3: return f"{n:<10}{len(x):>7} trades (too few for statistics)"
        s = statistics.stdev(x); t_ = statistics.mean(x) / (s / math.sqrt(len(x))) if s else float("nan")
        return f"{n:<10}{len(x):>7}{sum(x):>11,.0f}{statistics.mean(x):>9.2f}{t_:>7.2f}"
    print(f"{len(ev)} events, window -{a.before}/+{a.after} min. Event dates cover {min(ev).date()} to {max(ev).date()}; trades outside that range count as 'away' wrongly: trim your trade file to the event range.")
    print(f"{'group':<10}{'trades':>7}{'total':>11}{'mean':>9}{'t':>7}")
    print(line("near", near)); print(line("away", away))
    if len(near) < 30: print("Near-event group has fewer than 30 trades: treat any difference as noise.")
    elif sum(near) < 0: print(f"In this sample near-event trades lost {-sum(near):,.0f} in total; not tested for significance (one tested variant: confirm on other data).")
    else: print("In this sample near-event trades were profitable in total; not tested for significance.")

if __name__ == "__main__": main()
