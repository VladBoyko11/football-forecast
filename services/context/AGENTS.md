# context

The only owner of what cannot be downloaded again: texts of agents, news and frozen forecast runs. Everything is a file in git, in English.

| File | What it does |
|---|---|
| `files.py` | Writes a file in one step, refuses Cyrillic text, turns links between the project root and a folder |
| `texts.py` | `team_text` and `save_text`: profile, coach and morale in [docs/teams](../../docs/teams/README.md) |
| `news.py` | `save_news`, `find_news` and the search command, `saved_news` for the ranked archive |
| `runs.py` | `save_run`, `load_run`, `last_runs`: runs in `forecasts/runs/<number>.json`, written once and never changed |

```sh
python3 -m services.context.news <team> --search "injury OR injured" --since 2026-10-01
```

- `save_text` does not judge a text. Checks are in [model](../model/AGENTS.md) and run in `python3 -m services.teams --save`.
- A morale review marks its own stories as `is_current`. Earlier ones stay in `news.json` and stay searchable. A story is known by its date and link.
- The `event` name in `news.json` lets the [archive](../../docs/rules/morale.md#choosing-evidence) recognise repeat coverage.
- The search joins words with AND, knows `OR`, `NOT` and "quoted phrases", brings word forms together and ignores accents.
- A run holds the evidence, the notes of the analysts, prices and the report. To print one: `python3 -m services.forecast --replay <number>`.
