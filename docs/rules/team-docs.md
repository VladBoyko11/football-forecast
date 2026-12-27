# Team documentation

The folder `docs/teams/<team>`, the name in Latin letters, as in `services/match_data/clubs.py`.

| File | Written by | Contents |
|---|---|---|
| `README.md` | agent | Description and conclusions following the [template](../templates/team/README.md) |
| `ratings.md` | code | [Rating](ratings.md) of every player: five seasons, current, score, strength of the units |
| `tactics.md` | code | The team's and opponents' formations, playing profile, results against [styles](../tactics/README.md) |
| `coach.md` | code from the agent's data | [Coach](coach.md): career, formations over their career and now, results against every Premier League club |
| `coach.json` | agent | Career spells, formations according to publications, style, conclusion |
| `events.md` | code from the database | Yellow and red cards, corners, goals for and against from corners, free kicks and penalties over two years, with coverage |
| `europe.md` | code | European competitions over five seasons and the current one: how far they got, knockout ties, home and away, comparison with the Premier League, all matches |
| `head-to-head.md` | code | Head to head with every club in the current Premier League over five seasons and the current one |
| `seasons.md` | code | Five seasons and the current one: league position, points, goals, home and away, xG, other competitions, reconciliation of the table with the matches |
| `form.md` | code | Form in all competitions, every match of the season, upcoming matches |
| `squad.md` | code | Absences, expected lineup, players' form |
| `lineups.md` | code | [Regular lineup](lineups.md#lineup-quality) with each player's number of matches, key players, all the season's lineups, defensive line, central defence, holding midfield, attack: how often and with what result |
| `morale.md` | code from the agent's data | [Morale](morale.md) of the team and players, 10 news stories over a year |
| `morale.json` | agent | News and scores from which the code calculates `morale.md` |

Do not edit the code's files by hand. Update them before every forecast: `python3 -m services.team_docs <team>`.

## Description of the team

- Answers the question "what to expect from this team" rather than retelling the tables.
- Every conclusion rests on a number from a team file or on a news story with a link.
- Do not duplicate tables, link to the section. There must be a "Where to look" table at the top.
- Name the team's strongest [style](../tactics/README.md#styles), the highest ratings and those playing below their level.
- The review date goes at the bottom. Review the description after a change of coach, a transfer window or five new matches.

## Identical structure

The files, sections and columns of all teams are the same, the model is in the [templates](../templates/README.md#team). Check: `python3 -m services.team_docs.structure`. If there is no data for a section, the section stays and says there is no data.

## A new team

1. Check that the team is in `services/match_data/clubs.py`. All 20 clubs of the 2026/27 season are already there.
2. Run `python3 -m services.team_docs <team>`. It will create all the data files and a draft description from the template. The code skips seasons outside the Premier League and names them in a separate line.
3. Add the club's official site to [sources](../sources.md#news-sources). Check it: `python3 -m services.match_data.robots <url>`.
4. Pass the team to the [morale analyst](../../services/forecast/agents/morale-analyst.md) role: it will gather news in `morale.json`. Likewise pass it to the [coach analyst](../../services/forecast/agents/coach-analyst.md) role, it will describe the coach in `coach.json`. Then repeat step 2 so that the pages are updated.
5. Pass the team to the [team analyst](../../services/forecast/agents/team-analyst.md) role: it will fill in the description.
6. Update the row in the [list of teams](../teams/README.md) and run `python3 -m services.team_docs.structure` and `python3 -B docs/check_links.py`.
