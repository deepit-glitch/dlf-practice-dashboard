# Refresh Data — procedure

Triggered when Deepit says **"Refresh Data"** in the DLF Golf League project (MacBook Air on).

## 1. Rebuild the JSON (cloud workspace)
```bash
gh repo clone deepit-glitch/dlf-practice-dashboard /home/claude/dlf-practice-dashboard  # or git pull
cd /home/claude/dlf-practice-dashboard
python3 scripts/refresh.py            # re-scrapes every published round from Golf Genius (~4 min)
python3 scripts/build_exports.py /home/claude/desk
python3 scripts/build_pob.py /mnt/user-data/outputs
git add -A season5 scripts && git commit -m "Refresh Data: through R<n>" && git push
```
- `refresh.py` prints new rounds and any fourball whose result changed since the last file. Report both.
- If Golf Genius has no new round, say so; still push any score corrections.
- Golf Genius must be reachable (golfgenius.com on the allowlist).

## 2. Dashboard index.html (shimmering-cannoli)
File: `~/Library/CloudStorage/OneDrive-SaraInternationalPvt.Ltd/DLF League Season 4/Dashboard publish/index.html`
1. `device_stage_files` the file; copy it to `/mnt/user-data/outputs/index.html`.
2. `python3 -c "import sys;sys.path.insert(0,'scripts');import refresh,json;refresh.inject('/mnt/user-data/outputs/index.html',json.load(open('season5/season5_data.json')))"`
3. Keep a backup: commit the original as `Dashboard publish/backup/index_R<prev>.html`, then commit the new file over the original (expectedMtimeMs from staging).
4. Tell Deepit to drag the `Dashboard publish` folder onto Netlify Drop for the site (Claude can't upload to Netlify).

## 3. POB workbook → Bipin Bajaj
1. Commit `/mnt/user-data/outputs/DLF_S5_2026_Gross_POB_R1-R<n>.xlsx` to the OneDrive folder `DLF League Season 4/Data Requests/`.
2. WhatsApp it to Bipin BK Bajaj (919810187509) with `whatsapp__send_file`, using the Mac path of the committed file. Deepit approved this as a standing step on 7 Dec 2026, so no need to ask each time. The WhatsApp bridge only sends files inside `WHATSAPP_MEDIA_ROOTS`; the `DLF League Season 4` folder must be in that list. If the send fails, report the exact error.

## 4. Also refresh
- Strategy Desk artifact (slug `badbc296-f241-4098-8d34-396f6ff7c54b`): `publish_files` the three CSVs in `/home/claude/desk` (shared_live "public", artifact_title "Jeena Strategy Desk").
- Project docs `claude/season-5-2026-*.csv` from the same CSVs.

## Data rules (scraper)
- Each fourball is listed twice on Golf Genius; deduped by its four players.
- FB1–2 Best Ball, FB3–4 Scramble. Points from hole-by-hole net results in play order from the starting hole.
- X = pick-up, stored as par+3. Blank = None. Scores entered after the match was decided are kept.
- team_a: existing orientation kept; new rounds use the schedule's first-listed team.
- Names kept as on Golf Genius; `common.ALIAS` maps them to roster names.
