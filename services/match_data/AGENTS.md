# match_data

The only place from which the project goes online. It only reads. Source addresses and limits are in the [list of sources](../../docs/rules/sources.md).

Readers take [stored facts](../../docs/seasons/README.md) first and saved responses from `.cache` through `snapshots.py` for the rest, and work offline. If there is none yet, they name the command that downloads it. Only these go online: `download.py`, `fetch_raw_matches` and `find_teams`, the referee check of the forecast, and the permission check in `robots.py`.

| File | What it does |
|---|---|
| `source.py` | Request, retries, cache, the marker of an unfinished refresh. An error is a `SourceError` with the address |
| `snapshots.py` | Addresses of all responses and their saved copies |
| `stored.py` | Reads `docs/seasons/<season>.json`: `season_facts`, `stored_matches`, `part`. `STATS` names the statistics that are kept |
| `facts.py` | `store` writes final facts after a refresh. `python3 -m services.match_data.facts [<team> …]` shows what is stored |
| `memory.py` | Keeps results of heavy readers for one process, `forget` drops them after a refresh |
| `download.py` | `refresh` for some clubs, `python3 -m services.match_data.download` for every club and season |
| `clubs.py` | 20 Premier League clubs of 2026/27: folder name, id, English name |
| `matches.py` | Matches from all competitions, tables, match and season statistics, referees |
| `squads.py` | Lineups, minutes, goals, assists, player availability, joining dates, set-piece takers, who is near a ban |
| `history.py` | Seasons and matches of Premier League players from the Fantasy archive, `league_chances` — xG of every league match |
| `coaches.py` | Who is coach now and in each match, all of a coach's matches at any club |
| `europe.py` | European competitions: stages, knockout ties, how far the team got |
| `positions.py` | A player's role by formation, where they actually started, the best allocation of players to positions |
| `lines.py` | Lineup units: who starts together |
| `restarts.py` | `match_counts` — cards, corners and set-piece goals of each side, from statistics, events and commentary |
| `betking.py` | Turns saved BetKing prices into quotes, never goes online |
| `robots.py` | Whether a site allows our robots to read it |
| `meetings.py` | Head-to-head matches of two teams, looked up over six seasons and kept only in `.cache` |
| `derbies.py` | `derby_name` — local and old rivalries, a list written by hand |
| `analysis.py` | Form summaries, main players, expected lineup |
| `lineup_text.py`, `markdown.py` | Lineups, tables and numbers in English |

- A club's season is its own schedule. For league matches the league schedule wins, because a club schedule can be older.
- A side without statistics is absent, never zero. An unknown count is `None`. The source drops zero corners, `with_zeros` in `restarts.py` restores them.
- Matches of two clubs outside the current league have no cards and corners: their commentary is not downloaded.
- Matches that kick off together are ordered by id, so sums do not depend on the order of a response.
- Match times are in UTC in the code, Kyiv time in text.
- A stored match never changes, see [when a fact is written](../../docs/seasons/README.md#when-a-fact-is-written). A page from stored facts must equal the page from responses: check this after a change in `facts.py`.
- `SEASONS` are the seasons of the model and the pages. `MEETING_SEASONS` go further back and are used only for head to head.
- Every season update `CURRENT_SEASON` and `PAST_SEASONS` in `matches.py`, the clubs in `clubs.py` and the rivalries in `derbies.py`.
