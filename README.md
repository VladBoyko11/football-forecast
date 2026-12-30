# Project context

An agent forecasts Premier League matches from team documentation. Rules for agents are in [AGENTS.md](AGENTS.md). The project was created on 26.12.2026 on the model of personal-health (also known as personal-nutrition) and time-in-status: shared rules in docs, modules separate, each module with its own `AGENTS.md`, planning through BMAD.

## What is done

- Data collection from the official Premier League API, Fantasy and its archive: two completed seasons, 2024/25 and 2025/26, and the current 2026/27.
- [Final facts are stored once, everything else is looked up for every match](docs/rules/data.md#what-is-stored). Finished matches and seasons are in [docs/seasons](docs/seasons/README.md), on this computer only, because the repository is public.
- Team documentation for all 20 Premier League clubs of the 2026/27 season: `python3 -m services.teams` lists the teams and their pages.
- A [rating](docs/rules/ratings.md) of every player, [formations and styles](docs/tactics/README.md) with a guide to who has the advantage, European competitions, head to head, set-piece takers, big chances and goals by period.
- Lineups and units for the whole season, [morale](docs/rules/morale.md) assessed afresh before every forecast.
- Each team's [coach](docs/rules/coach.md): formations over their career and now, results against Premier League clubs.
- [Rating of a published lineup](docs/rules/lineups.md#lineup-quality): regular or not, positions, key players.
- [Templates](docs/templates/README.md) for the team pages and a check that the structure is the same.
- A model based on goals and xG, tested on past seasons together with lineups and formations.
- A forecast as one result: winner, score, total goals. Accuracy on past seasons is in the [forecast rule](docs/rules/forecast.md#accuracy).
- Everything lasting that an agent wrote is a file: [team texts](docs/teams/README.md), [tactics](docs/tactics/README.md), frozen forecast runs in `forecasts/runs`. The [context module](services/context/AGENTS.md) owns them.
- Numbers are calculated from the stored facts and responses of the sources saved in `.cache`. A fresh clone downloads them with the first `python3 -m services.teams --refresh <team>`. There is no database: `data/football.db` and `data/backups` from earlier versions are no longer read and can be deleted.
- [Links by question](docs/links.md): which page to open for cards, corners, the referee, lineups and news of every club.
- Cards, corners and set-piece goals of every team over two years, on its `events` page.
- The [match character](docs/rules/character.md): who attacks, who defends, active or passive, and the tempo, predicted before every forecast.
- The [best bet](docs/rules/betting.md) from the BetKing line with a grade of its price. A [card and a corner analyst](docs/rules/betting.md#cards-and-corners-check) check both teams before it is chosen.
- Everything stored is in [English](docs/rules/language.md).
- The [forecast procedure](services/forecast/run.md) includes fresh news for both teams, tactical fit and [agent roles](services/forecast/AGENTS.md#roles). The [post-match updater](services/forecast/agents/updater.md) brings in the finished match and checks that its facts are stored.

## What is next

1. Accounting for the absence of a goalkeeper and defenders. For now the code counts only chance creators, and the agent names a defensive absence as a risk.
2. A summary of forecast accuracy once at least 30 forecasts have built up. By then `python3 -m services.forecast.review` also shows how often tempo calls, active or passive calls and bets were right, and the weights in [match character](docs/rules/character.md#how-the-call-is-used) and [betting](docs/rules/betting.md) can be set from data.

The plans are in `_bmad-output`: [forecast agents](_bmad-output/plan-forecast-agents.md), [the plan for the database, match character and bets](_bmad-output/plan-sqlite-match-analysis.md), [the plan for team data in SQLite](_bmad-output/plan-team-data-in-sqlite.md), [the plan for docs and links instead of SQLite](_bmad-output/plan-docs-and-links-context.md), [the plan for match behaviour and stored facts](_bmad-output/spec-match-behaviour-and-stored-facts.md), `plan-football-forecast-foundation.md`, `plan-ratings-tactics-exact-forecast.md`, `plan-european-cups.md`, `plan-lines-morale-templates.md`, `plan-lineup-quality-agent.md`, `plan-coach-profile.md`, `plan-three-teams.md`, `plan-expected-lineup-positions.md`, [the plan for Coventry, Crystal Palace and Arsenal](_bmad-output/plan-coventry-palace-arsenal.md), [the plan for Tottenham, Liverpool, Aston Villa and Sunderland](_bmad-output/plan-tottenham-liverpool-villa-sunderland.md), [the plan for the remaining eight teams](_bmad-output/plan-remaining-eight-teams.md).

## BMAD

The BMAD 7.2.1 skills are in `.agents/skills`, with links to them in `.claude/skills`. The versions are pinned in `skills-lock.json`. Start a new change with `bmad-build`, the plan is saved in `_bmad-output`.
