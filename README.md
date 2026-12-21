# Sport calendar feed

`sport.ics` is a subscribed calendar feed (served from `main` via raw.githubusercontent.com).

## How it is built

- Fixtures live in `data/*.json`, one file per competition/season.
- Run `python3 tools/build_feed.py` to regenerate `sport.ics`. It sorts events, folds lines,
  and uses `data/state.json` to bump `SEQUENCE`/`LAST-MODIFIED` only for events that changed.
- Never edit `sport.ics` by hand.

## Conventions

- Titles: `<code>: HOME v AWAY` with 3-letter team codes. Codes: `RU` rugby union, `RL` rugby
  league, `CR` cricket, `IH` ice hockey, `MS` motorsport, `TN` tennis.
- `"alarm": true` adds a 30-minute alert. Used for closely followed teams/series
  (All Blacks, Rugby World Cup, Blues, Warriors, Supercars, F1, Minnesota Wild, Black Caps).
  Alerts only go on timed events; all-day placeholders get one when times are published.
- `"status": "provisional"` (with a `note`) marks anything whose date, time or venue is not
  confirmed; it shows as tentative with the note in the description.
- **No spoilers.** No results or scores anywhere. Knockout and finals fixtures keep placeholder
  titles (e.g. `RU: RWC Quarter-final 1 (W38 v W40)`) and are never updated with the teams that
  qualified, since that would reveal earlier results.
