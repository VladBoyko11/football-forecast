# database

A local SQLite file, `data/football.db`. No server, no embeddings, no RAG: SQL selects the facts, FTS5 searches the news. The file is not stored in git. It is the only store of team data and tactics.

| File | What it does |
|---|---|
| `schema.sql` | Tables, indexes and search of the current version, 3 |
| `upgrade_2.sql`, `upgrade_3.sql` | Change an older database step by step. A copy goes to `data/backups` first |
| `__init__.py` | `connect`, `backup`, `sync`, reading matches, xG and player seasons, the check that text is in English |
| `migrate.py` | Imports source responses into the tables. Repeated runs change only what is new |
| `texts.py` | `save_text` and `save_tactic`, the tracked export and its restore |
| `news.py` | `save_news`, `find_news` and the search command |

```sh
python3 -m services.database
python3 -m services.database --live
python3 -m services.database --check
python3 -m services.database --backup
python3 -m services.database --export
python3 -m services.database.news <team> --search "injury OR injured" --since 2026-10-01
```

The first command imports from the cache without network access, `--live` downloads everything. `teams --refresh` and `forecast` refresh the teams they need themselves. Readers go through [match_data](../match_data/AGENTS.md) and never write.

## What is stored

| Data | Tables | Can be downloaded again |
|---|---|---|
| Teams, matches, statistics, xG, referees, events | `teams`, `matches`, `match_stats`, `match_xg`, `officials`, `events` | yes |
| Cards, corners, set-piece goals | `restarts`, view `restart_sides` | yes |
| Lineups with coach and shape, players in matches | `lineups`, `match_players`, `players` | yes |
| Player seasons, recent league matches, the Fantasy list | `player_seasons`, `player_matches`, `fantasy_players` | yes |
| Availability of players, every change | `availability` | only the current state, **not the history** |
| Coaches in charge, league tables, season totals | `coaches`, `standings`, `season_stats` | yes |
| Profile, coach and morale texts, every version | `team_texts` (`kind`, `updated`), the latest is current | **no** |
| Career spells of described coaches | `coach_spells` | rebuilt from `team_texts` |
| All news ever saved | `news`, search table `news_search` | **no** |
| Descriptions of formations and styles | `tactics` | **no** |
| Forecast files and frozen runs | `forecasts`, `forecast_runs` | files: from `forecasts`; runs: **no** |
| What has been imported | `sync_state` | rebuilt by the import |

- The [morale review](../../docs/rules/morale.md#choosing-evidence) holds the current selection and the ranked archive. Only the main selection has `is_current=1`. Earlier stories stay searchable with `is_current=0`.
- An unknown count is `NULL`, never zero. The source drops zero corners, `with_zeros` in `restarts.py` restores them.

## The tracked copy

`data/context.json` is the one file of `data/` kept in git: `team_texts`, `news`, `tactics` and `forecast_runs`. `teams --save`, `tactics --save`, a forecast run on the default database and `--export` update it. When a new database is filled, `python3 -m services.database` restores the texts, news and tactics first and the forecast runs after the matches are imported. History of availability is not in the copy, so run `--backup` before moving or deleting the database.

## Changing the schema

Raise `VERSION` in `__init__.py`, edit `schema.sql` and add `upgrade_<n>.sql`. A new table that cannot be downloaded again also goes into `TABLES` and `restore` in `texts.py`.
