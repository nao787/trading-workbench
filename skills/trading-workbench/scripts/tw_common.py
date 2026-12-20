"""Shared helpers for the trading-workbench scripts (standard library only)."""
import csv, re
from datetime import datetime

TIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%Y%m%d %H%M%S", "%Y%m%d %H%M", "%Y%m%d",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M",
    "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
    "%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y", "%m/%d/%Y", "%Y.%m.%d",
)


def ptime(s):
    """Parse a timestamp in many common export formats. Fractional seconds and 'Z'/offsets are dropped (no timezone conversion)."""
    s = s.strip().strip('"')
    parts = s.split()
    if len(parts) == 3 and len(parts[0]) == 8 and parts[0].isdigit() and parts[1].isdigit():  # NinjaTrader tick: yyyyMMdd HHmmss fffffff
        s = parts[0] + " " + parts[1]
    if s.endswith("Z"): s = s[:-1]
    s = re.sub(r"\s*[+-]\d{2}:?\d{2}$", "", s) if len(s) > 12 else s   # drop UTC offset such as " -0500" (no conversion)
    if "T" in s and ("+" in s[10:] or s[10:].count("-") > 0): s = s[:19]
    if s.count(".") == 1 and ":" in s: s = s.split(".")[0]
    for f in TIME_FORMATS:
        try: return datetime.strptime(s, f)
        except ValueError: pass
    raise ValueError(f"Cannot parse time: {s!r}")


def money(s):
    """'$1,234.50', '(12.5)', '-12,5', '12.5 USD' -> float."""
    t = str(s).strip().replace("\u2212", "-").replace("$", "").replace("USD", "").replace("EUR", "").replace(" ", "").replace("\u00a0", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if "," in t and "." in t:
        t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    elif "," in t:
        after = t.split(",")[-1]
        t = t.replace(",", ".") if (t.count(",") == 1 and len(after) <= 2) else t.replace(",", "")
    v = float(t)
    if v != v or v in (float("inf"), float("-inf")): raise ValueError(f"not a number: {s!r}")
    return -v if neg else v


def sniff_delim(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = [l for l in (f.readline() for _ in range(40)) if l.strip()][:20]
    if not lines: raise SystemExit(f"{path}: file is empty")
    first = {d: lines[0].count(d) for d in (";", "\t", ",")}   # header line decides: notes/decimals further down can contain other characters
    if max(first.values()) > 0: return max((";", "\t", ","), key=lambda d: first[d])
    return max((";", "\t", ","), key=lambda d: sum(l.count(d) for l in lines))


def read_rows(path):
    d = sniff_delim(path)
    with open(path, encoding="utf-8-sig", newline="", errors="replace") as f:
        return list(csv.reader(f, delimiter=d))


def read_trades(path):
    """Read a unified trade file (output of import_trades.py or mtf_backtest.py). Returns list of dicts sorted by entry time."""
    rows = read_rows(path)
    if not rows: raise SystemExit(f"{path}: file is empty")
    h = [c.strip().lower() for c in rows[0]]
    need = ("entry_time", "pnl")
    for k in need:
        if k not in h: raise SystemExit(f"{path}: column '{k}' missing (found: {h}). Use import_trades.py first.")
    ix = {k: h.index(k) for k in h}
    out = []
    for r in rows[1:]:
        if len(r) < len(h) or not r[ix["pnl"]].strip(): continue
        t = dict(entry_time=ptime(r[ix["entry_time"]]), pnl=money(r[ix["pnl"]]))
        t["exit_time"] = ptime(r[ix["exit_time"]]) if "exit_time" in ix and r[ix["exit_time"]].strip() else t["entry_time"]
        t["side"] = int(float(r[ix["side"]])) if "side" in ix and r[ix["side"]].strip() else 0
        for k in ("entry", "exit", "mfe", "mae"):
            if k in ix and r[ix[k]].strip():
                try: t[k] = float(r[ix[k]].replace(",", "."))
                except ValueError: pass
        out.append(t)
    out.sort(key=lambda t: t["entry_time"])
    return out


def _looks_like_ohlc(r):
    try:
        o, h, l, c = [float(x.replace(",", ".")) for x in r[1:5]]
    except (ValueError, IndexError):
        return False
    return h >= max(o, c) and l <= min(o, c)


def price_table(path):
    """Open a price file (bars or ticks), with or without header. Streams: safe for multi-GB tick files.
    Returns (header_list, row_iterator). Header-less NinjaTrader-style files are recognised:
    6+ columns -> time;open;high;low;close;volume ; fewer -> time;price;..."""
    d = sniff_delim(path)
    f = open(path, encoding="utf-8-sig", newline="", errors="replace")
    rd = csv.reader(f, delimiter=d)
    first = next((r for r in rd if any(c.strip() for c in r)), None)
    if first is None:
        f.close(); raise SystemExit(f"{path}: file is empty")
    try:
        ptime(first[0]); headerless = True
    except ValueError:
        headerless = False
    if headerless:
        n = len(first)
        if n >= 6 or (n == 5 and _looks_like_ohlc(first)):
            head = ["time", "open", "high", "low", "close"] + (["volume"] if n >= 6 else []) + [f"x{i}" for i in range(6, n)]
        else:
            head = ["time", "price"] + [f"x{i}" for i in range(2, n)]
    else:
        head = [c.strip().lower() for c in first]

    def gen():
        try:
            if headerless: yield first
            for r in rd:
                if r and any(c.strip() for c in r): yield r
        finally:
            f.close()
    return head, gen()
