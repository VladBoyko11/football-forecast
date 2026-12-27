# Templates

## Team

The [team](team/README.md) folder is the structure, the same for all teams. A new team's folder has the same files, sections and columns.

| File | Contents | Filled in by |
|---|---|---|
| [README.md](team/README.md) | Description and conclusions | [team analyst](../../services/forecast/agents/team-analyst.md) |
| [morale.json](team/morale.json) | 10 news stories of the year and their scores | [morale analyst](../../services/forecast/agents/morale-analyst.md) |
| [coach.json](team/coach.json) | Career, formations according to publications and the coach's style | [coach analyst](../../services/forecast/agents/coach-analyst.md) |
| [form.md](team/form.md) | Current form | code |
| [squad.md](team/squad.md) | Players and absences | code |
| [lineups.md](team/lineups.md) | Regular lineup with each player's match count, key players, units, all lineups of the season | code |
| [ratings.md](team/ratings.md) | Player ratings | code |
| [morale.md](team/morale.md) | Morale | code, from `morale.json` |
| [coach.md](team/coach.md) | Coach: formations over the career and now, results against Premier League clubs | code, from `coach.json` |
| [tactics.md](team/tactics.md) | Formations and style | code |
| [events.md](team/events.md) | Cards, corners and set pieces over two years | code, from the database |
| [europe.md](team/europe.md) | European competitions | code |
| [head-to-head.md](team/head-to-head.md) | Head to head | code |
| [seasons.md](team/seasons.md) | Five seasons and the current one | code |

Files written by the code do not need to be copied: `python3 -m services.team_docs <team>` creates them, and takes the description stub from here. The procedure is in the [new team rule](../rules/team-docs.md#a-new-team).

To check that all teams match the templates: `python3 -m services.team_docs.structure`. If you change the structure, change the template first, then the code and all the teams.

## Forecast

[forecast.md](forecast.md) — one file per match, `forecasts/YYYY-MM-DD-home-away.md`.
