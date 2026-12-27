# database

A local SQLite file, `data/football.db`. No server, no embeddings, no RAG: SQL selects the facts, FTS5 searches the news. The file is not stored in git.

| File | What it does |
|---|---|
| `schema.sql` | Tables, indexes and search of the current version |
| `upgrade_2.sql` | Changes an older database to version 2. A copy goes to `data/backups` first |
| `__init__.py` | `connect`, `backup`, reading matches, xG and player seasons, the check that text is in English |
| `migrate.py` | Imports saved source responses and agent files. Repeated runs change only what is new |
| `news.py` | `save_news`, `find_news` and the search command |

```sh
python3 -m services.database
python3 -m services.database --live
python3 -m services.database --check
python3 -m services.database --backup
python3 -m services.database.news <team> --search "injury OR injured" --since 2026-10-01
```

The first command imports from the cache without network access, `--live` also refreshes the sources. `team_docs` and `forecast` refresh the teams they need themselves.

## What is stored

| Data | Tables | Can be rebuilt |
|---|---|---|
| Matches, statistics, xG, referees | `matches`, `match_stats`, `match_xg`, `officials`, `events` | yes, from sources |
| Cards, corners, set-piece goals | `restarts`, view `restart_sides` | yes |
| Lineups and players | `lineups`, `match_players`, `players`, `player_seasons`, `availability` | yes, except the history of `availability` |
| Team profile, coach and morale now | `team_context`, `coach_spells` | yes, from the team files |
| All news ever saved | `news`, search table `news_search` | **no** |
| Every version of coach and morale assessments | `context_history` | **no** |
| Forecast files and frozen runs | `forecasts`, `forecast_runs` | runs: **no** |

- `morale.json` holds the ten most important stories now. When a story leaves the ten, its row stays with `is_current=0`.
- Make a backup before moving or deleting the file: news history and forecast runs exist only here.
- An unknown count is `NULL`, never zero. The source drops zero corners, `with_zeros` in `restarts.py` restores them.
- To change the schema: raise `VERSION`, edit `schema.sql` and add `upgrade_<n>.sql`.
