# forecast

| File | What it does |
|---|---|
| [run.md](run.md) | The forecast procedure from start to finish |
| `prediction.py` | `predict` — expected goals step by step: strength, lineups, formations |
| `local.py`, `__main__.py` | The forecast, match character and best bet, saved in the database and `data/context.json`: `python3 -m services.forecast <home> <away>` |
| `brief.py` | The full comparison of two teams, `--detail` |
| `read_line.js` | Reads prices from an open BetKing page, [how to use it](../../docs/rules/betting.md#reading-the-line) |
| `tempo.py` | Real tempo of this season's matches by opponent, for the match analyst: `python3 -m services.forecast.tempo <home> <away>` |
| `review.py` | Saved forecasts against results: `python3 -m services.forecast.review` |

Calculations are in [model](../model/AGENTS.md), the limits of the forecast are in the [rule](../../docs/rules/forecast.md).

## Roles

The forecast is run by the main chat agent. It hands six parts to subagents. If there are no subagents, it does them itself using the same files.

| Role | Task | Writes |
|---|---|---|
| Main agent | Data, forecast, response | `forecasts` |
| [team-analyst](agents/team-analyst.md) | The profile of one team | `profile` text, through `teams --save` |
| [coach-analyst](agents/coach-analyst.md) | The current coach's career, formations and style | `coach` text, through `teams --save` |
| [morale-analyst](agents/morale-analyst.md) | 10 news stories of the year and the morale of one team | `morale` text, through `teams --save` |
| [lineup-analyst](agents/lineup-analyst.md) | Absences and expected lineups before publication | no |
| [match-analyst](agents/match-analyst.md) | What kind of game it will be | `data/notes/<fixture id>.json` |
| [lineup-rater](agents/lineup-rater.md) | Quality of the published lineup: regular or not, positions, key players | no |
