# forecast

| File | What it does |
|---|---|
| [run.md](run.md) | The forecast procedure from start to finish |
| `prediction.py` | `predict` — expected goals step by step: strength, lineups, formations |
| `local.py`, `__main__.py` | The forecast, match character, best bet and the analysts' findings, frozen in `forecasts/runs`: `python3 -m services.forecast <home> <away>` |
| `notes.py` | Checks the notes of the match, card and corner analysts, an error names the field. Before the forecast: `python3 -m services.forecast.notes character\|cards\|corners <fixture id>` |
| `counts.py` | Cards or corners of both teams before one match, with the derby and players near a ban or the corner takers: `python3 -m services.forecast.counts cards <home> <away>` |
| `brief.py` | The full comparison of two teams, `--detail` |
| `read_line.js` | Reads prices from an open BetKing page, [how to use it](../../docs/rules/betting.md#reading-the-line) |
| `tempo.py` | Who attacked and who defended in past matches, active and passive games, results by tempo and formation, starter overlap and roles: `python3 -m services.forecast.tempo <home> <away>` |
| `review.py` | Identify a finished meeting with `--finished <home> <away>` or compare saved forecasts with results: `python3 -m services.forecast.review` |

Calculations are in [model](../model/AGENTS.md), the limits of the forecast are in the [rule](../../docs/rules/forecast.md).

## Roles

The main agent delegates the work in the [forecast procedure](run.md). The CLI calculates and freezes reports. It does not start agents.

Codex uses [project settings](../../.codex/config.toml) and [role settings](../../.codex/agents/). Claude Code uses [project settings](../../.claude/settings.json) and [role settings](../../.claude/agents/). Each host points to the same instructions below.

Every agent writes only its own files, named in the table. Refreshes, coach saves and forecast commands download data: run them one at a time, because the source limits requests, and wait for one to finish before anyone reads the pages. Never let two agents save texts of the same team at once. Research, morale reviews of different teams and the two count analysts can run in parallel. If a host lacks delegates, follow the same role files in order.

| Role | Task | Writes |
|---|---|---|
| Main agent | Data, forecast, choice of the bet, response | `forecasts` |
| [updater](agents/updater.md) | Both clubs after a finished match | Refresh, check of the stored facts |
| [team-analyst](agents/team-analyst.md) | The profile of one team: style, strengths, weaknesses, the long-term picture | `profile` text, through `teams --save` |
| [coach-analyst](agents/coach-analyst.md) | The current coach's career, formations and style | `coach` text, through `teams --save` |
| [morale-analyst](agents/morale-analyst.md) | Recent events and morale of one team before a match | `morale` review, through `teams --save`, not in git |
| [lineup-analyst](agents/lineup-analyst.md) | Absences and expected lineups before publication | no |
| [match-analyst](agents/match-analyst.md) | Who attacks, who defends, active or passive, the tempo | `data/notes/<fixture id>.json` |
| [card-analyst](agents/card-analyst.md) | Yellow cards and card points of both teams, the referee, players near a ban, the derby, which card selections to reject | `data/notes/<fixture id>-cards.json` |
| [corner-analyst](agents/corner-analyst.md) | Corners of both teams, the takers, which corner selections to reject | `data/notes/<fixture id>-corners.json` |
| [lineup-rater](agents/lineup-rater.md) | Quality of the published lineup: regular or not, positions, key players | no |
