#!/usr/bin/env python3
"""Read the private SyncWith Win_rate_rolling sheet and refresh data/meta_created.json.

The dashboard refresh calls this after the Meta pull. A successful Meta pull
already writes each ad's own creation date, so the sheet is used only while
that pull is unavailable. The sheet stays private: the job authenticates as a
Google service account whose JSON key is GOOGLE_SERVICE_ACCOUNT_JSON, and the
spreadsheet must be shared with that account as a viewer.

A missing key, or a failed read, leaves the committed snapshot in place and
does not fail the refresh.
"""
import base64
import csv
import json
import os
import pathlib
import subprocess
import sys
import time
from urllib import parse, request as urlreq
from urllib.error import HTTPError, URLError

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import win_rate_sheet

SPREADSHEET_ID = "10gI8ywgjCygmBII6u5DBVrN2HqWkiOiUdKaGbHUoHcg"
SHEET_RANGE = "Win_rate_rolling!A:D"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def service_account():
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        return None
    info = json.loads(raw)
    if not info.get("client_email") or not info.get("private_key"):
        raise ValueError("GOOGLE_SERVICE_ACCOUNT_JSON is missing client_email or private_key")
    return info


def access_token(info):
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "cryptography"], check=True)
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

    now = int(time.time())
    header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claim = b64url(json.dumps({
        "iss": info["client_email"],
        "scope": SCOPE,
        "aud": TOKEN_URL,
        "iat": now,
        "exp": now + 3600,
    }, separators=(",", ":")).encode())
    signing_input = f"{header}.{claim}".encode()
    key = serialization.load_pem_private_key(info["private_key"].encode(), password=None)
    signature = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    body = parse.urlencode({
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": f"{header}.{claim}.{b64url(signature)}",
    }).encode()
    req = urlreq.Request(TOKEN_URL, data=body, method="POST")
    with urlreq.urlopen(req, timeout=60) as resp:
        token = json.load(resp).get("access_token")
    if not token:
        raise ValueError("Google token response had no access_token")
    return token


def download(token, dest):
    query = parse.urlencode({"majorDimension": "ROWS", "valueRenderOption": "FORMATTED_VALUE"})
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/{SPREADSHEET_ID}/values/"
           f"{parse.quote(SHEET_RANGE)}?{query}")
    req = urlreq.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urlreq.urlopen(req, timeout=120) as resp:
        values = json.load(resp).get("values") or []
    if len(values) < 2:
        raise ValueError("Win_rate_rolling sheet returned no rows")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(values)
    return len(values)


def meta_pull_wrote_dates():
    path = ROOT / "data" / "meta_created.json"
    if not path.exists():
        return False
    source = json.loads(path.read_text()).get("source") or ""
    return source.startswith("Meta Marketing API")


def main():
    if meta_pull_wrote_dates():
        print("Win Rate dates: Meta pull already wrote ad creation dates; sheet skipped")
        return
    try:
        info = service_account()
    except (ValueError, json.JSONDecodeError) as e:
        print(f"WARNING Win Rate sheet skipped ({e}); keeping the committed snapshot")
        return
    if info is None:
        print("GOOGLE_SERVICE_ACCOUNT_JSON not set: Win Rate sheet skipped, committed snapshot kept")
        return
    dest = ROOT / "raw" / "win_rate.csv"
    snapshot = (ROOT / "data" / "meta_created.json").read_bytes()
    try:
        rows = download(access_token(info), dest)
        added = win_rate_sheet.merge(dest)
        print(f"Win Rate sheet: {rows} rows read, {added} ads dated by ad set creation time")
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, OSError, json.JSONDecodeError) as e:
        (ROOT / "data" / "meta_created.json").write_bytes(snapshot)
        detail = e
        if isinstance(e, HTTPError):
            detail = f"HTTP {e.code}"
        print(f"WARNING Win Rate sheet skipped ({detail}); keeping the committed snapshot")


if __name__ == "__main__":
    main()
