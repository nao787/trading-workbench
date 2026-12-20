#!/usr/bin/env python3
"""Watches the official rule pages of every firm in propfirms/*.json for changes (standard library only).

  python check_updates.py [--update-state] [--stale-days 35] [--only slug1,slug2] [--timeout 25]

For each source URL: fetch, strip scripts/tags/whitespace, hash the visible text, compare with
propfirms/_state.json. Prints CHANGED / NEW / UNREACHABLE / STALE. With --update-state the new hashes are saved.
It cannot tell WHAT changed or read JavaScript-only pages (those show as 'thin'): a human or Claude must re-read
changed pages and update the JSON (set last_checked). Never auto-publish changes unreviewed.
Hash noise (cookie banners, dates, counters) can cause false CHANGED: judge by re-reading."""
import os, sys, re, json, glob, time, hashlib, argparse, urllib.request, urllib.error, urllib.robotparser, http.client
from urllib.parse import urlparse
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); PF = os.path.join(HERE, "..", "propfirms")
UA = "trading-workbench-rule-watch/1.0 (open-source monitor of public prop-firm rule pages; low volume)"
_robots = {}; _last = {}


def allowed(url):
    u = urlparse(url); base = f"{u.scheme}://{u.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser(); rp.set_url(base + "/robots.txt")
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
            rp.parse(urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore").splitlines())
        except Exception: rp = None   # no/unreadable robots.txt: treated as allowed
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)


def text_of(url, timeout):
    host = urlparse(url).netloc
    wait = 2.0 - (time.time() - _last.get(host, 0))
    if wait > 0: time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000).decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style|noscript|svg|head)\b.*?</\1>", " ", raw)
    t = re.sub(r"(?s)<[^>]+>", " ", raw)
    t = re.sub(r"&[a-z#0-9]+;", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update-state", action="store_true"); ap.add_argument("--stale-days", type=int, default=35)
    ap.add_argument("--only", default=""); ap.add_argument("--timeout", type=int, default=25)
    a = ap.parse_args()
    sp = os.path.join(PF, "_state.json")
    state = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    only = {s for s in a.only.split(",") if s}
    changed = []; today = date.today()
    for fp in sorted(glob.glob(os.path.join(PF, "*.json"))):
        if os.path.basename(fp).startswith("_"): continue
        try: rec = json.load(open(fp, encoding="utf-8"))
        except Exception as e: print(f"!! {os.path.basename(fp)}: invalid JSON ({e})"); continue
        slug = rec.get("slug") or os.path.basename(fp)[:-5]
        if only and slug not in only: continue
        try: age = (today - datetime.strptime(str(rec.get("last_checked", "1970-01-01")), "%Y-%m-%d").date()).days
        except ValueError: age = 9999
        if age > a.stale_days: print(f"STALE      {slug}: last_checked {rec.get('last_checked')} ({age} days)")
        for s in rec.get("sources", []):
            url = s.get("url"); key = f"{slug}|{url}"
            if not url or not str(url).startswith("https://"): continue
            if s.get("manual"): print(f"MANUAL     {slug}: {url} (bots cannot read it: re-read by hand)"); continue
            if not allowed(url): print(f"ROBOTS     {slug}: {url} (disallowed by robots.txt: re-read by hand)"); continue
            try: t = text_of(url, a.timeout)
            except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
                print(f"UNREACHABLE {slug}: {url} ({type(e).__name__})"); continue
            h = hashlib.sha256(t.encode()).hexdigest()[:16]; thin = len(t) < 800
            old = state.get(key)
            if old is None: print(f"NEW        {slug}: {url}{' [thin: probably JS-rendered, check by hand]' if thin else ''}")
            elif old["hash"] != h: print(f"CHANGED    {slug}: {url} ({old['len']} -> {len(t)} chars)"); changed.append(slug)
            state[key] = {"hash": h, "len": len(t), "date": str(today)} if (a.update_state or old is None) else old
    if a.update_state or not os.path.exists(sp):
        json.dump(state, open(sp, "w", encoding="utf-8"), indent=1)
    print(f"\n{len(set(changed))} firm(s) with changed pages: {', '.join(sorted(set(changed))) or '-'}")


if __name__ == "__main__":
    main()
