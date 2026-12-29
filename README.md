# Bloom & Bond — Creative Performance Dashboard

Ad-level Meta creative performance for Bloom & Bond. The app is React and Vite, built by GitHub Actions and published to GitHub Pages:

**https://the-bloomandbond.github.io/bloom-bond-dashboard/**

`vite.config.js` sets `base` to `/bloom-bond-dashboard/`. That path is the repository name, which is unchanged, so project Pages keeps serving the site there. The favicon in `index.html` uses Vite's `%BASE_URL%`, so it follows `base`.

The date picker re-totals spend and the other metrics from daily rows. Win rates stay launch-cohort based, and their spend is the same Triple Whale batch spend as the other tabs. New-customer numbers open on Triple Attribution, lifetime. The 7-day + views option stays available. Visitors decrypt `data/latest.json` in the browser. The Data Clean Up tab renames dimension values and can push `data/mappings.json` to this repository with a GitHub token entered in the browser (stored only in that browser).

## Data sources

`raw/` and `public/data/latest.json` are gitignored. Each refresh pulls live numbers, then `scripts/build.py` reads the committed files under `data/`.

### Triple Whale SQL API

`scripts/fetch_tw_sql.py` posts to `https://api.triplewhale.com/api/v2/orcabase/api/sql` with header `x-api-key` (secret `TW_API_KEY`).

- Shop: `6f36e3-2.myshopify.com`
- Channel: `facebook-ads` (AD ACC 6, SLD Ad Acc 1, and Pinnacle)
- Model and window, named in every query: `Triple Attribution + Views`, `7_days`. Without them the API returns lifetime rows.
- A second pull stores `Triple Attribution` + `lifetime` new-customer numbers. The dashboard defaults to that lifetime model, the same one used in reporting, and can switch to the 7-day model.

That pull supplies pixel revenue and orders, new-customer revenue and orders, and visitors. It writes `raw/tw_ads.tsv`, `raw/tw_weekly.csv`, and `raw/tw_daily.csv`, then runs the build.

### Meta Graph API

`scripts/fetch_meta.py` calls the Marketing API (`graph.facebook.com` v23.0) with secret `META_ACCESS_TOKEN`. It reads AD ACC 6 (`act_1431743774796886`), SLD Ad Acc 1 (`act_2138674693666259`), and Pinnacle (`act_805669362399011`). Spend, Meta-reported revenue and purchases (the ad account's own 7-day click / 1-day view attribution, the same figures as Ads Manager), impressions, and clicks replace Triple Whale's copy of those fields. The pull also rewrites `data/meta_created.json` in the runner (date created and lifetime spend). Days older than 14 days are cached in `raw/meta_cache` between workflow runs.

With no token, or if the API errors, the script removes its outputs and exits 0. The refresh continues and those metrics stay on Triple Whale.

### SyncWith Win_rate sheet

Until a Meta token is available, new Win Rate launches come from the `Win_rate_rolling` tab of [FB/Google Raw Data-Emmanuel](https://docs.google.com/spreadsheets/d/10gI8ywgjCygmBII6u5DBVrN2HqWkiOiUdKaGbHUoHcg). That tab is a SyncWith report for the last 30 days only. `scripts/fetch_win_rate.py` reads it on each refresh and `scripts/win_rate_sheet.py` adds ads that are not already stored. Ads that fall out of the 30-day window stay in the stored list. Those ads use ad set creation time. The Meta seed through 2026-10-24, and the Win Rate snapshot through 2026-12-23, stay in place.

The older `Win_rate` tab does not need to keep refreshing. The dashboard already stored that history.

The sheet is private. The job reads it as a Google service account:

1. In Google Cloud, enable the Google Sheets API and create a service account. Download its JSON key.
2. Share the spreadsheet with the service account email as a viewer.
3. Save the JSON key as the Actions secret `GOOGLE_SERVICE_ACCOUNT_JSON`.

If the secret is missing, or the read fails, the refresh keeps the committed snapshot and still publishes. A successful Meta pull skips the sheet, because that pull already has each ad's own creation date.

Point the SyncWith report at `Win_rate_rolling`, set its date range to the last 30 days, schedule that refresh, and keep the columns `Account name`, `Ad Name`, `Ad set creation time`, and `Amount spent`. Do not add `Day`. Spend after the date already stored for an ad comes from the dashboard's daily refresh.

### Hand-maintained `data/` snapshots

These files are committed. The hourly job does not push them back. A Meta pull, or the Win Rate sheet read, can overwrite `meta_created.json` on the runner before the build. That copy is not committed.

| File | Role |
| --- | --- |
| `definitions.csv` | Current naming-convention codes (concept, reason, angle, format, type, origin, awareness). |
| `legacy_map.json` | Old `LP:…_PC:…_AG:{…}` tags mapped onto that sheet. |
| `name_map.csv` | Meta ad ID → new ad name, for ads whose name in Meta cannot be changed. `scripts/build.py` applies validated rows before it parses names. |
| `mappings.json` | Dimension renames from the Data Clean Up tab. The browser loads this file from the repository on every visit (`raw.githubusercontent.com`) and applies it on top of the manifest. Save pushes it through the GitHub Contents API. |
| `notion_attributes.json` | Snapshot of the Notion B&B Ads database. The build joins these attributes onto creatives. |
| `meta_history.json` | One-off Ads Manager export (`scripts/meta_history.py`): launch month and spend from before the reporting window, used for win-rate cohorts. |
| `meta_created.json` | Meta date created and lifetime spend. The committed file is the seed; a successful Meta pull refreshes it on the runner. Until then, each refresh adds newer ads from the SyncWith `Win_rate_rolling` sheet. Those ads use ad set creation time. |

Revenue / ROAS / purchases are Meta-reported, 7-day click / 1-day view. New-customer revenue, NCROAS, pixel revenue, and new-visitor share are the Triple Whale pixel. The default new-customer lens is Triple Attribution, lifetime. A toggle switches those figures to Triple Attribution + Views, 7-day.

## Dates

| Constant | Value | Where | Meaning |
| --- | --- | --- | --- |
| `CLEAN_START` | **2026-04-01** | `scripts/fetch_tw_sql.py`, `scripts/fetch_meta.py` | First day of the reporting window. |
| `MAX_DAYS` | **400** | `scripts/fetch_tw_sql.py` | The window runs from `CLEAN_START` through today, and never longer than this. |
| `TW_COMPLETE` / `NC_START` | **2026-09-05** | fetch script / `scripts/build.py` | Triple Whale per-ad pixel and new-customer data is complete from this day. NCROAS and NC CPA divide only by spend from here. Earlier spend is still shown. |
| `PIXEL_FIX` | **2026-10-19** | `scripts/fetch_tw_sql.py` | Before this day, pixel new-customer numbers are scaled to Meta-reported revenue on the Meta channel. From this day, the pixel is used as Triple Whale reported it. |
| `LAUNCH_LOOKBACK` | **2025-01-01** | `scripts/fetch_tw_sql.py` | How far back the fetch looks for an ad's first spend day. This is not the reporting window. |

## Repository secrets

Settings → Secrets and variables → Actions. The workflow reads the names below and does not print the values.

| Secret | Required | Used for |
| --- | --- | --- |
| `TW_API_KEY` | yes | Triple Whale SQL API. `fetch_tw_sql.py` exits if it is missing. |
| `META_ACCESS_TOKEN` | for Ads Manager numbers | Meta Graph API. If it is unset, the job still succeeds and uses Triple Whale for spend and Meta-reported metrics. |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | for Win Rate after 24 Oct 2026 | JSON key of a Google service account that can view the SyncWith spreadsheet. If it is unset, the job keeps the committed Win Rate snapshot. |
| `DASHBOARD_PASSWORD` | yes | Encrypts `public/data/latest.json` (PBKDF2-SHA256, AES-256-GCM). The same password unlocks the site. The deploy fails without it, so plaintext is not published. `generated_at` stays readable so the schedule gate can check freshness. |
| `MCP_KEY` | no | 32 random bytes, base64url. Encrypts `public/data/mcp.json`, the copy a Claude connector reads. If unset, that file is skipped. |

The token the Data Clean Up tab uses is not one of these secrets. It is a fine-grained personal access token with contents read and write, pasted into the browser.

## Deploy and schedule

`.github/workflows/deploy-pages.yml`:

- **Push to `main`** and **Run workflow** always fetch, build, and deploy.
- **Schedule:** four checks an hour, at minutes 7, 22, 37, and 52. Those cron minutes are UTC, and they are the same minutes in New York. GitHub delays or skips some scheduled runs, so the extra slots are there to get a run started. The gate rebuilds only when the live `data/latest.json` `generated_at` is older than 3.5 hours (12600 seconds). The other checks stop after a few seconds, so the Triple Whale pull still runs only when a rebuild is due. The header shows the refresh time in New York time.
- That live URL is derived from `github.repository`: `https://<owner>.github.io/<repo>/data/latest.json`, with the owner and repo lowercased. A move to another owner updates the check without editing the workflow.
- Node 22, `npm ci`, `npm run build`, then `actions/upload-pages-artifact` and `actions/deploy-pages`.
- The build step sets `VITE_GITHUB_REPOSITORY` from `github.repository`. `vite.config.js` injects it as the owner/repo the Data Clean Up tab fetches and pushes. A local build that sets neither `VITE_GITHUB_REPOSITORY` nor `GITHUB_REPOSITORY` falls back to `The-BloomandBond/bloom-bond-dashboard`.
- **Keepalive:** on a scheduled run, if `.github/heartbeat` has not been committed in 21 days, the workflow commits a timestamp and pushes it. GitHub turns scheduled workflows off after 60 days without repository activity, and this repo does not commit performance data. The hourly cron and the 21-day heartbeat are unchanged.

## Local

Python 3 and Node 22.

```bash
npm ci
npm run dev      # http://localhost:5173/bloom-bond-dashboard/
npm run build    # writes dist/; this is the command CI runs
```

`npm run dev` needs `public/data/latest.json`, which the fetch produces and git ignores. To refresh it on your machine:

```bash
TW_API_KEY=... META_ACCESS_TOKEN=... GOOGLE_SERVICE_ACCOUNT_JSON=... python3 scripts/fetch_tw_sql.py --no-encrypt
```

`--no-encrypt` leaves `latest.json` readable so the UI opens without the password. Omit the flag and set `DASHBOARD_PASSWORD` to encrypt the way CI does. `encrypt_data.py` installs the `cryptography` package if it is missing. Set `MCP_KEY` only when you want `mcp.json`.

To bake a different repository into a local production build (mappings fetch and push):

```bash
GITHUB_REPOSITORY=The-BloomandBond/bloom-bond-dashboard npm run build
```

## Moving the repository again

Published builds take owner and repo from `GITHUB_REPOSITORY`. Change `base` in `vite.config.js` only if the repository is renamed. The fallback string in that file matters for local builds that do not set the variable.
