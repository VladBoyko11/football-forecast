# context

The only owner of what cannot be downloaded again: texts of agents and frozen forecast runs. Everything is a file in English. All of it is in git except the morale reviews.

| File | What it does |
|---|---|
| `files.py` | Writes a file in one step, refuses Cyrillic text, turns links between the project root and a folder |
| `texts.py` | `team_text` and `save_text`: profile and coach in [docs/teams](../../docs/teams/README.md), the last morale review in `data/morale` |
| `runs.py` | `save_run`, `load_run`, `last_runs`: runs in `forecasts/runs/<number>.json`, written once and never changed |

- `save_text` does not judge a text. Checks are in [model](../model/AGENTS.md) and run in `python3 -m services.teams --save`.
- News is [never stored](../../docs/rules/data.md#what-is-stored). A morale review is replaced by the next one, so the run keeps the whole review it used.
- A run holds everything that was looked up for the match: absences and lineups, the morale reviews, earlier meetings, the ratings of the starters on that day, the notes of the analysts, prices and the report. The formula of the forecast may change later, the run does not. To print one: `python3 -m services.forecast --replay <number>`.
