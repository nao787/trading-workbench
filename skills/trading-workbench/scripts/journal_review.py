#!/usr/bin/env python3
"""Journal review: what do deviations from your own plan cost? (standard library only)

  python journal_review.py journal.csv

journal.csv: see references/journal_template.csv. Needed columns: pnl, followed_rules (yes/no/y/n/1/0/true/false).
Optional: date, strategy, signal_reason, notes, stop, entry, exit, side.
Output: P&L of plan-following vs rule-breaking trades, per strategy, the worst rule-breaking trades with your notes,
and (if entry/exit/stop/side are filled) the realised R-multiple. Honest limit: the 'followed_rules' flag is your own
judgement; rate it right after the trade, not after seeing the result."""
import sys, os, statistics, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import read_rows, money

YES = {"yes", "y", "1", "true", "ja", "j"}; NO = {"no", "n", "0", "false", "nein"}


def stats(x):
    if not x: return "0 trades"
    s = f"{len(x)} trades, total {sum(x):,.2f}, mean {statistics.mean(x):.2f}"
    if len(x) >= 3 and statistics.stdev(x):
        s += f", t {statistics.mean(x) / (statistics.stdev(x) / math.sqrt(len(x))):.2f}"
    return s


def main():
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    try: sys.stdout.reconfigure(errors="replace")   # notes may contain characters the console cannot print
    except AttributeError: pass
    rows = read_rows(sys.argv[1])
    if not rows: raise SystemExit("File is empty.")
    h = [c.strip().lower() for c in rows[0]]
    for k in ("pnl", "followed_rules"):
        if k not in h: raise SystemExit(f"Column '{k}' missing. Found: {h}")
    ix = {k: i for i, k in enumerate(h)}; got = {True: [], False: []}; unk = 0; short = 0; noside = 0; per = {}; bad = []; rs = []
    for r in rows[1:]:
        if len(r) < len(h) or not r[ix["pnl"]].strip(): short += 1; continue
        try: p = money(r[ix["pnl"]])
        except ValueError: continue
        f = r[ix["followed_rules"]].strip().lower()
        if f in YES: ok = True
        elif f in NO: ok = False
        else: unk += 1; continue
        got[ok].append(p)
        if "strategy" in ix and r[ix["strategy"]].strip(): per.setdefault(r[ix["strategy"]].strip(), []).append(p)
        if not ok: bad.append((p, r[ix["date"]] if "date" in ix else "", r[ix["notes"]] if "notes" in ix else ""))
        try:
            sd_txt = r[ix["side"]].strip().lower()
            sd_map = {"long": 1, "buy": 1, "b": 1, "short": -1, "sell": -1, "s": -1}
            e, x, s = (float(r[ix[k]].replace(",", ".")) for k in ("entry", "exit", "stop"))
            sd = sd_map[sd_txt] if sd_txt in sd_map else float(sd_txt.replace(",", "."))
            risk = abs(e - s)
            if risk > 0: rs.append((x - e) * sd / risk)
        except (KeyError, ValueError): noside += 1
    print(f"Followed plan : {stats(got[True])}\nBroke rules   : {stats(got[False])}\nUnrated rows skipped: {unk}; rows without pnl or too short: {short}")
    if got[True] and got[False]:
        d = statistics.mean(got[True]) - statistics.mean(got[False])
        a_, b_ = got[True], got[False]
        if len(a_) > 2 and len(b_) > 2 and statistics.variance(a_) + statistics.variance(b_) > 0:
            se = math.sqrt(statistics.variance(a_) / len(a_) + statistics.variance(b_) / len(b_)); wt = d / se if se else float("nan")
        else: wt = float("nan")
        print(f"Mean difference (followed minus broke): {d:+.2f} per trade; Welch t {wt:.2f}" + (" (|t| below 2: could be chance)" if not abs(wt) >= 2 else ""))
        if min(len(got[True]), len(got[False])) < 30: print("Fewer than 30 trades in a group: the difference may be chance.")
        print(f"P&L of the rule-breaking trades: {sum(got[False]):,.2f} (positive means they made money; not a counterfactual, and the flag is your own judgement).")
    if per:
        print("\nBy strategy:"); [print(f"  {k}: {stats(v)}") for k, v in sorted(per.items())]
    if bad:
        print("\nWorst rule-breaking trades:"); [print(f"  {p:,.2f}  {d}  {n}") for p, d, n in sorted(bad)[:5]]
    if noside and rs is not None: print(f"\n{noside} rows had no usable entry/exit/stop/side for the R-multiple.")
    if rs: print(f"\nRealised R-multiple (needs entry/exit/stop/side): mean {statistics.mean(rs):.2f} over {len(rs)} trades")

if __name__ == "__main__": main()
