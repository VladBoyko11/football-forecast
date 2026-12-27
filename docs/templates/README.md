# Templates

## Team

The [team](team/profile.md) templates are the structure of the [team pages](../rules/team-docs.md#pages), the same for all teams: the same pages, sections and columns.

| Template | Describes | Filled in by |
|---|---|---|
| [profile.md](team/profile.md) | `profile`: description and conclusions | [team analyst](../../services/forecast/agents/team-analyst.md) |
| [morale.json](team/morale.json) | Morale text: 10 news stories of the year and their scores | [morale analyst](../../services/forecast/agents/morale-analyst.md) |
| [coach.json](team/coach.json) | Coach text: career, formations according to publications and the coach's style | [coach analyst](../../services/forecast/agents/coach-analyst.md) |
| [form.md](team/form.md) | Current form | code |
| [squad.md](team/squad.md) | Players and absences | code |
| [lineups.md](team/lineups.md) | Regular lineup with each player's match count, key players, units, all lineups of the season | code |
| [ratings.md](team/ratings.md) | Player ratings | code |
| [morale.md](team/morale.md) | Morale | code, with the morale text |
| [coach.md](team/coach.md) | Coach: formations over the career and now, results against Premier League clubs | code, with the coach text |
| [tactics.md](team/tactics.md) | Formations and style | code |
| [events.md](team/events.md) | Cards, corners and set pieces over two years | code |
| [europe.md](team/europe.md) | European competitions | code |
| [head-to-head.md](team/head-to-head.md) | Head to head | code |
| [seasons.md](team/seasons.md) | Five seasons and the current one | code |

Pages built by the code are not written or copied anywhere: `python3 -m services.teams <team> <page>` builds them on request. Agents use the first three templates for a draft and [save it](../rules/team-docs.md#saving-a-text).

To check that all teams match the templates: `python3 -m services.teams.structure`. If you change the structure, change the template first, then the code and the stored profiles.

## Forecast

[forecast.md](forecast.md) — one file per match, `forecasts/YYYY-MM-DD-home-away.md`.
