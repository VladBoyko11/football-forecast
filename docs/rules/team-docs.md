# Team documentation

Team documentation is a set of pages for each team, built on request from the local database `data/football.db`. The team name is in Latin letters, as in `services/match_data/clubs.py`.

```sh
python3 -m services.teams
python3 -m services.teams arsenal
python3 -m services.teams arsenal form#summary tactics
```

The first command lists teams and pages, the second prints the profile, the third pages or single sections. Reading works offline.

## Pages

| Page | Data | Contents |
|---|---|---|
| `profile` | agent's text | Description and conclusions following the [template](../templates/team/profile.md) |
| `ratings` | code from matches | [Rating](ratings.md) of every player: five seasons, current, score, strength of the units |
| `tactics` | code from matches | The team's and opponents' formations, playing profile, results against [styles](tactics:styles) |
| `coach` | code from matches and the agent's coach text | [Coach](coach.md): career, formations over their career and now, results against every Premier League club |
| `events` | code from matches | Yellow and red cards, corners, goals for and against from corners, free kicks and penalties over two years, with coverage |
| `europe` | code from matches | European competitions over five seasons and the current one: how far they got, knockout ties, home and away, comparison with the Premier League, all matches |
| `head-to-head` | code from matches | Head to head with every club in the current Premier League over five seasons and the current one |
| `seasons` | code from matches | Five seasons and the current one: league position, points, goals, home and away, xG, other competitions |
| `form` | code from matches | Form in all competitions, every match of the season, upcoming matches |
| `squad` | code from matches | Absences, expected lineup, players' form |
| `lineups` | code from matches | [Regular lineup](lineups.md#lineup-quality) with each player's number of matches, key players, all the season's lineups, defensive line, central defence, holding midfield, attack: how often and with what result |
| `morale` | code from matches and the agent's morale text | [Morale](morale.md) of the team and players, recent and archived evidence |

Refresh the data before every forecast: `python3 -m services.teams --refresh <team>`.

## Saving a text

Agents write three texts: `profile` in Markdown, `coach` and `morale` in JSON following the [templates](../templates/README.md#team).

1. Write a draft to `data/drafts/<team>-<kind>.md` or `.json`.
2. Run `python3 -m services.teams --save <team> <kind> <draft>`. It checks the draft, stores it and updates `data/context.json`. If there are errors, it names them and stores nothing: fix the draft and run it again.

Older versions are kept by review date, the latest is current. A second save with the same date replaces that version. Saving the coach also refreshes the team from the sources.

`data/` is not in git, except `data/context.json`: the tracked copy of team texts, all news, tactics and saved forecast runs. A fresh clone restores them with `python3 -m services.database --live`.

## References

Team texts, forecasts and tactics point to stored pages with references, not file paths:

- `[text](team:arsenal/form#summary)` for a team page or its section;
- `[text](tactics:low-block)` or `(tactics:styles#style-matchups)` for a tactics description or comparison.

The read commands accept a reference as it is: `python3 -m services.teams team:arsenal/form#summary`. External sources are normal https links. Texts link rules as `docs/rules/<file>.md`.

## Description of the team

- Answers the question "what to expect from this team" rather than retelling the tables.
- Every conclusion rests on a number from a team page or on a news story with a link.
- Do not duplicate tables, link to the section. There must be a "Where to look" table at the top.
- Name the team's strongest [style](tactics:styles), the highest ratings and those playing below their level.
- The review date goes at the bottom. Review the description after a change of coach, a transfer window or five new matches.

## Identical structure

The pages, sections and columns of all teams are the same, the model is in the [templates](../templates/README.md#team). Check: `python3 -m services.teams.structure [team]`. If there is no data for a section, the section stays and says there is no data.

## A new team

1. Check that the team is in `services/match_data/clubs.py`. All 20 clubs of the 2026/27 season are already there.
2. Run `python3 -m services.teams --refresh <team>`. The pages leave out seasons outside the Premier League and name them in a separate line.
3. Add the club's official site to [sources](sources.md#news-sources). Check it: `python3 -m services.match_data.robots <url>`.
4. Pass the team to the [morale analyst](../../services/forecast/agents/morale-analyst.md) and the [coach analyst](../../services/forecast/agents/coach-analyst.md). Each finishes with `--save`.
5. Pass the team to the [team analyst](../../services/forecast/agents/team-analyst.md): it writes the description and finishes with `--save`.
6. Run `python3 -m services.teams.structure <team>` and `python3 -B -m services.checks.links`.
