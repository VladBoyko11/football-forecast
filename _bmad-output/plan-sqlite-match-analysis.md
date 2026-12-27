---
title: Local match analysis from English SQLite data
type: feature
ticket: ''
created: '2026-12-27'
status: done
baseline_revision: 'NO_VCS'
route: full
route_source: auto
risk: high
review: thorough
review_source: auto
lenses_ran: []
review_loop_iteration: 0
context: [AGENTS.md, docs/sources.md, docs/rules/data.md, docs/rules/forecast.md, services/forecast/run.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

The existing forecast repeatedly generates full club reports and lacks a fixture-specific assessment of tempo and prices. Build a local SQL workflow with English context, two years of disciplinary, corner and restart data, a predicted match script and one ranked BetKing selection alongside the score and total. Success means a repeatable local import for all 20 clubs and a reproducible forecast that can decline a market with insufficient evidence.

## Boundaries & Constraints

Always preserve source attribution, pre-kickoff cutoffs, the historical predictions and the distinction between unavailable and zero. Keep responses in the user's language. Never place wagers, bypass source restrictions, infer unavailable odds, count shots as goals, or use RAG.

## I/O & Edge-Case Matrix

| ID | Scenario | Input | Observable behaviour | Failure |
|---|---|---|---|---|
| M1 | Repeat migration | Unchanged cache | Same keys and facts | Roll back failed writes |
| M2 | Sparse coverage | Missing source field | Show denominator | Leave unknown values null |
| M3 | Defensive matchup | Earlier match data | Explain tempo and alternate path | Shrink weak evidence |
| M4 | Market ranking | Dated betking.com.ua line | Compare compatible quoted selections | Abstain on stale, mismatched or unsupported lines |
| M5 | Late request | Kickoff passed | Preserve locked forecast | No new verdict |

</frozen-after-approval>

## Code Map

- [services/database](../services/database/AGENTS.md): schema, import, news history, search, backups.
- `services/match_data/restarts.py`: cards, corners and set-piece goals of each side. `betking.py`: saved prices to quotes.
- `services/model/events.py`, `character.py`, `markets.py`: expected counts, match character, price of every selection.
- `services/forecast/local.py`: the report and frozen runs. `review.py`: results of saved forecasts.
- `services/team_docs/events.py`: the team page with two-year totals.
- Rules: [betting](../docs/rules/betting.md), [match character](../docs/rules/character.md), [language](../docs/rules/language.md).

## Migration plan

SQLite from the Python standard library, one local file `data/football.db`, no server and no RAG. The Markdown and JSON files stay the readable source for agents, SQL serves the calculations and keeps history.

| Step | From | To | Check |
|---|---|---|---|
| 1. Backup | the whole project without git history | `data/backups/ukrainian-context-2026-12-27.tar.gz` | The archive opens and holds all 20 teams |
| 2. Clubs and matches | saved Premier League schedules, six seasons | `teams`, `matches` | One row per match id, foreign keys |
| 3. Match details | statistics, events, commentary, referees | `match_stats`, `events`, `restarts`, `officials` | Goals by type add up to the score, otherwise the match is left out |
| 4. Players and lineups | line-ups, Fantasy, Fantasy archive | `players`, `player_seasons`, `lineups`, `match_players`, `availability` | Ids shared by both sources |
| 5. Team context | team `README.md`, `coach.json`, `morale.json` | `team_context`, `coach_spells`, `context_history` | 20 teams, English only |
| 6. News | `morale.json` of every team | `news`, `news_search` | A story that leaves the ten stays with `is_current=0` |
| 7. Old forecasts | `forecasts/*.md` | `forecasts` | Every file is linked to its match |
| 8. New forecasts | each run | `forecast_runs` | Never changed, not possible after kickoff |

The import runs in one transaction: an error leaves the previous state. A repeated run skips files that did not change. An older database is copied to `data/backups` before its version is raised. To roll back, put the copy in place of `football.db`; to start over, delete the file and run `python3 -m services.database`, which loses only news history and saved runs.

## Tasks & Acceptance

- [x] Back up the unversioned project before translation.
- [x] Convert documentation, inputs, generators, templates, tests, rules and roles to English. Add the rule and an automatic check.
- [x] Create the schema, the import, version upgrades and backups. Check counts and foreign keys.
- [x] Keep the history of news and assessments. Add FTS5 search.
- [x] Collect two years of cards, corners and set-piece goals with coverage for all 20 clubs. Add a page to every team.
- [x] Model counts per match, test them on past matches, name what cannot be foreseen.
- [x] Predict match character, measure its effect, let the analyst's call move the numbers within measured limits.
- [x] Read the BetKing line, price its selections, name one with an honest grade.
- [x] Update the workflow, roles and templates. Save every run and review it after the match.

**Acceptance criteria**

- When importing existing records, each fixture shall have one canonical identity.
- When reporting two-year data, the service shall include all twenty clubs with coverage counts.
- When reading a future fixture, the agent shall receive the script, score, total and market decision without loading full club reports.
- When a required live source fails, the service shall stop the live forecast.
- When publishing context, the project shall enforce English for stored analysis.

## Implementation Notes

- The first translation was done by a machine and garbled football terms. It was replaced by a new translation from the original, with automatic comparison of numbers, links and table cells.
- The source leaves out corner counts equal to zero. Treating them as unknown raised averages, so zeros are restored when the opponent has a value.
- BetKing counts a red card as two. The first version compared card prices with yellow cards only.
- The number of shots in the league rose from 25.0 to 27.7 per match this season. Without a correction for the recent level the model saw false value in “under” bets.
- A tempo signal taken directly from statistics made goal totals less accurate, 0.0018 ± 0.0008 in the Brier score. So statistics only set the chances of each tempo, and numbers move only with the analyst's call.

## Plan Change Log

- 28.12.2026: news history and FTS5 added at the user's request.
- 28.12.2026: match character may change the verdict. The first version kept it as an explanation only, the user asked for it to count.
- 28.12.2026: a bet is named even without value, with the grade “overpriced” and advice to skip. The service abstains only when prices are missing, stale or belong to another match.

## Open Limits

- Trust in the model against the bookmaker and the weight of the analyst's confidence are judgements. Set them from `python3 -m services.forecast.review` after 30 matches.
- Set-piece goals and penalties of a team cannot be foreseen from its past, so they stay at the league average.
- Prices are read by the agent in the browser, not by code.

## Verification

- Unit tests of all modules, listed in [AGENTS.md](../AGENTS.md#commands).
- `python3 -m services.database --check`, `python3 -m services.teams.structure`, `python3 -B -m services.checks.links`, `python3 -B -m services.checks.language`.
- `python3 -m services.model.checks`, `event_checks` and `character_checks` on past seasons.
- A full run for Tottenham Hotspur – Brighton with 49 real BetKing prices.
