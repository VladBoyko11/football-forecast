# match_data

The only place from which the project goes online. It only reads. Source addresses and limits are in the [list of sources](../../docs/rules/sources.md).

Readers take data from the [database](../database/AGENTS.md) through `store.py` and work offline. Only these go online: the database refresh (`snapshots.py` and the `fetch_*` functions), `season_managers` and `find_teams` in `coaches.py`, the archive readers in `history.py`, and the permission check in `robots.py`.

| File | What it does |
|---|---|
| `source.py` | Request, retries, cache. An error is a `SourceError` with the address |
| `store.py` | Read-only access to the database: queries, team texts, saved news, remembered results |
| `clubs.py` | 20 Premier League clubs of 2026/27: folder name, id, English name |
| `matches.py` | Matches from all competitions, tables, match and season statistics |
| `squads.py` | Lineups, minutes, goals, assists, player availability |
| `history.py` | Seasons and matches of Premier League players from the Fantasy archive, `league_chances` — xG of every league match |
| `coaches.py` | Who is coach now and in each match, all of a coach's matches at any club |
| `europe.py` | European competitions: stages, knockout ties, how far the team got |
| `positions.py` | A player's role by formation, where they actually started, the best allocation of players to positions |
| `lines.py` | Lineup units: who starts together |
| `restarts.py` | Cards, corners and set-piece goals of each side, from statistics, events and commentary |
| `snapshots.py` | Source responses for the database import, downloaded or from the cache |
| `betking.py` | Turns saved BetKing prices into quotes, never goes online |
| `robots.py` | Whether a site allows our robots to read it |
| `meetings.py` | Head-to-head matches of two teams |
| `analysis.py` | Form summaries, main players, expected lineup |
| `lineup_text.py`, `markdown.py` | Lineups, tables and numbers in English |

- Match times are in UTC in the code, Kyiv time in text.
- Every season update `CURRENT_SEASON` and `PAST_SEASONS` in `matches.py` and the clubs in `clubs.py`.
