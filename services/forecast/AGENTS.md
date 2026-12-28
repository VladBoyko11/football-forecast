# forecast

| File | What it does |
|---|---|
| [run.md](run.md) | The forecast procedure from start to finish |
| `prediction.py` | `predict` — expected goals step by step: strength, lineups, formations |
| `local.py`, `__main__.py` | The forecast, match character and best bet, saved in the database and `data/context.json`: `python3 -m services.forecast <home> <away>` |
| `brief.py` | The full comparison of two teams, `--detail` |
| `read_line.js` | Reads prices from an open BetKing page, [how to use it](../../docs/rules/betting.md#reading-the-line) |
| `tempo.py` | Season and venue results by tempo and formation, starter overlap and roles: `python3 -m services.forecast.tempo <home> <away>` |
| `review.py` | Identify a finished meeting with `--finished <home> <away>` or compare saved forecasts with results: `python3 -m services.forecast.review` |

Calculations are in [model](../model/AGENTS.md), the limits of the forecast are in the [rule](../../docs/rules/forecast.md).

## Roles

The main agent delegates the work in the [forecast procedure](run.md). The CLI calculates and freezes reports. It does not start agents.

Codex uses [project settings](../../.codex/config.toml) and [role settings](../../.codex/agents/). Claude Code uses [project settings](../../.claude/settings.json) and [role settings](../../.claude/agents/). Each host points to the same instructions below.

Only one agent may write to the database or export at a time. Wait for each refresh, save or forecast command and its export to finish before starting another writer. This includes coach saves and their automatic refresh. Pass the completed work to the next specialist. Read-only research can run in parallel. If a host lacks delegates, follow the same role files in order.

| Role | Task | Writes |
|---|---|---|
| Main agent | Data, forecast, response | `forecasts` |
| [updater](agents/updater.md) | Both clubs after a finished match | Refresh and coordinate specialists |
| [team-analyst](agents/team-analyst.md) | The profile of one team | `profile` text, through `teams --save` |
| [coach-analyst](agents/coach-analyst.md) | The current coach's career, formations and style | `coach` text, through `teams --save` |
| [morale-analyst](agents/morale-analyst.md) | Recent events, ranked archive and morale of one team | `morale` text, through `teams --save` |
| [lineup-analyst](agents/lineup-analyst.md) | Absences and expected lineups before publication | no |
| [match-analyst](agents/match-analyst.md) | What kind of game it will be | `data/notes/<fixture id>.json` |
| [lineup-rater](agents/lineup-rater.md) | Quality of the published lineup: regular or not, positions, key players | no |
