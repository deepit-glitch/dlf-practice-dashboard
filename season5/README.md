# Season 5 (2026) league data

`season5_data.json` is the full DLF Golf League Season 5 dataset as built for the Jeena Legends dashboard: standings, fourball results (`match_explorer`), hole-by-hole player scores (`player_round_scores`), handicaps (`current_hcps`, `hcp_reductions`) and more. Source: Golf Genius.

**Update after every round:** replace `season5_data.json` with the `{"as_of_round": ...}` object from the latest dashboard build (include `player_round_scores`) and push to `main`. Claude reads it from here to refresh the "Jeena Strategy Desk" page and the DLF Golf League project files, so no computer needs to be on.

`python3 scripts/build_exports.py OUT_DIR` turns it into `fourballs.csv`, `scores.csv` and `handicaps.csv`.
