# Stored facts

Final facts of matches and seasons, written by the code. Agents read them through the [team pages](../rules/team-docs.md#pages), never directly. What belongs here is decided by the [data rule](../rules/data.md#what-is-stored).

**The files are not in git.** The repository is public and the sources do not allow [publishing copies of their data](../rules/sources.md#data-for-the-code). A fresh clone creates them with the first `python3 -m services.teams --refresh <team>`.

| File | What it holds |
|---|---|
| `<season>.json`, for example `2025.json` for 2025/26 | Every finished league match and every other match of the present clubs. A completed season also has the table, club totals and player lines |

To see what is stored, and whether the last match of a team is already there: `python3 -m services.match_data.facts [<team> …]`.

## When a fact is written

- After every successful refresh, for matches played at least two days ago. Until then the source still corrects them, and pages read them from the last refresh.
- Only from a response downloaded after that moment. A part that is missing is `null`, and a later refresh tries again. Goals from corners and free kicks need the text commentary, which is downloaded only for the last two years, so older matches keep `counts` empty. Their cards and corners are read from `stats` and `events`.
- A stored part is not requested or changed again. To rebuild a season, delete its file and run a refresh, which then downloads every season again.
- The table, totals and player lines are written once the season is over, after 15 July.

## Fields

One match is one line.

| Field | Contents |
|---|---|
| `id`, `kickoff`, `competition`, `stage`, `ground` | Fixture id, start in UTC, competition, stage, stadium |
| `home`, `away`, `home_id`, `away_id` | Clubs |
| `score`, `half_time`, `penalties` | Goals after the match and at half-time, shoot-out |
| `referee` | Name, empty when the source has none |
| `stats` | Per club: xG and xG on target, shots, shots on target, shots from the box, big chances created, scored and missed, touches and entries into the box, final-third entries, saves, possession, recoveries, passes, long balls, crosses, fast breaks, set pieces, corners, cards |
| `counts` | Per club: cards, card points, corners and goals from corners, free kicks and penalties |
| `lineups` | Per side: formation, coaches, squad with positions |
| `events` | Per side: goals, cards and substitutions with their minutes |

At the top of the file: `season`, `statistics` with the names of the kept statistics, and for a completed season `table`, `totals` and `players`, where a player line is position, minutes, points, xG and xA together. If the code needs a statistic that is not in `statistics`, the file counts as lost: the next refresh is a complete one and writes it again. A table without all clubs of the league, or totals without all numbers, are looked up again.
