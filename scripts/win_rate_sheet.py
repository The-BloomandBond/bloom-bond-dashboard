#!/usr/bin/env python3
"""Update data/meta_created.json from the rolling SyncWith Win_rate sheet.

The sheet has one row per ad per ad set: Account name, Ad Name, Ad set creation
time, Amount spent. SyncWith puts a title row above those headers. The rolling
sheet only covers a recent window, so this update adds new ads and leaves ads
that have dropped out of the window in place. Ads already in the Meta seed keep
their "Date created" and spend. A new ad uses the earliest ad set creation time,
because SyncWith does not expose the ad's own creation date, and its Amount spent
is the Meta spend inside the rolling window.

    python3 scripts/win_rate_sheet.py raw/win_rate.csv
"""
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACCOUNTS = {
    "AD ACC 6 (-5)": "act_1431743774796886",
    "SLD Ad Acc 1 (-5)": "act_2138674693666259",
    "5099 - V3 - PIN 1816 MUSA CC 01 - Pinnacle": "act_805669362399011",
}
COLUMNS = ("Account name", "Ad Name", "Ad set creation time", "Amount spent")
UPDATED = re.compile(r"Last updated (\d{4}-\d{2}-\d{2})")


def money(v):
    return round(float(str(v or "0").replace("$", "").replace(",", "") or 0), 2)


def sheet_rows(path):
    """Return the SyncWith last-updated date, if the title row has one, and the data rows."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        raw = list(csv.reader(fh))
    header_at = next((i for i, row in enumerate(raw) if row and row[0].strip() == "Account name"), None)
    if header_at is None:
        raise ValueError("Win_rate sheet is missing the Account name header")
    updated = None
    for row in raw[:header_at]:
        found = UPDATED.search(" ".join(row))
        if found:
            updated = found.group(1)
    header = [c.strip() for c in raw[header_at]]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ValueError("Win_rate sheet is missing columns: " + ", ".join(missing))
    rows = []
    for row in raw[header_at + 1:]:
        if not any(cell.strip() for cell in row):
            continue
        rows.append({header[i]: (row[i] if i < len(row) else "") for i in range(len(header))})
    return updated, rows


def merge(path):
    dest = ROOT / "data" / "meta_created.json"
    mc = json.loads(dest.read_text())
    seed = [a for a in mc["ads"] if a.get("src") != "adset"]
    kept = {(a["a"], a["n"].strip()): a for a in mc["ads"] if a.get("src") == "adset"}
    known = {(a["a"], a["n"].strip()) for a in seed}
    updated, rows = sheet_rows(path)
    spend_through = updated or mc.get("sheet_end") or mc["export_end"]
    added = 0
    seen = 0
    fresh = set()
    sheet_end = mc.get("sheet_end") or mc["export_end"]
    for r in rows:
        acct = ACCOUNTS.get((r.get("Account name") or "").strip())
        name = (r.get("Ad Name") or "").strip()
        created = (r.get("Ad set creation time") or "")[:10]
        if not (acct and name and created):
            continue
        seen += 1
        sheet_end = max(sheet_end, created)
        key = (acct, name)
        if key in known:
            continue
        row = kept.get(key)
        if row is None:
            kept[key] = {"n": name, "a": acct, "c": created, "s": money(r.get("Amount spent")),
                         "src": "adset", "spend_through": spend_through}
            fresh.add(key)
            added += 1
        else:
            row["c"] = min(row["c"], created)
            # A new ad can appear once per ad set. Sum those rows. An ad stored
            # earlier keeps its saved spend, because the rolling window's Amount
            # spent is not the ad's spend since the export.
            if key in fresh:
                row["s"] = round(row["s"] + money(r.get("Amount spent")), 2)
    if not seen:
        raise ValueError("Win_rate rolling sheet produced no usable rows")
    mc["ads"] = seed + list(kept.values())
    mc["sheet_end"] = sheet_end
    mc["sheet_source"] = "SyncWith Win_rate_rolling, ad set creation time"
    dest.write_text(json.dumps(mc, separators=(",", ":")))
    print(f"kept {len(seed)} seed ads and {len(kept) - added} earlier sheet ads; "
          f"added {added} ads from the rolling sheet through {sheet_end}")
    return added


def main(path):
    merge(path)


if __name__ == "__main__":
    main(sys.argv[1])
