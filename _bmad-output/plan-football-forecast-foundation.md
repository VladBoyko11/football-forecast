---
title: 'Basic football-forecast architecture and documentation for two teams'
type: feature
ticket: ''
created: '2026-12-26'
status: built
baseline_revision: 'NO_VCS'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, docs/architecture.md, docs/sources.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** a Premier League match forecast needs the teams' history, current form, lineups and absences gathered in one place. Without this the agent answers from memory, and that is out of date.

**Approach:** a new project modelled on personal-health (personal-nutrition) and time-in-status: shared context in docs, services separate, agent roles separate. The code gathers figures from official Premier League data, the agent writes the conclusions. The first two teams are Newcastle and Manchester City.

**Success signal:** one command updates a team's documentation, a second outputs the data for a forecast of the real Newcastle – Manchester City match on 26.12.2026.

## Boundaries & Constraints

**Always:**
- Statistics for five completed seasons, 2021/22–2025/26, and the current 2026/27.
- Form is calculated from all official matches: Premier League, cups, Europe. Friendlies are not included in the calculation.
- Home and away figures are always separate.
- The lineup is analysed twice: the expected one from previous matches and the official one once published.
- Injured players, suspended players and those who have left are taken from a source with a date, not from memory.
- Every source is recorded in docs/sources.md along with what is taken from it.

**Never:**
- Do not take data from sites whose robots.txt is closed to Anthropic's robots.
- Do not invent missing data and do not silently substitute old data.
- Do not describe the other 18 teams in this change.
- Do not place bets or advise on them.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Match with penalties | `PenaltyShootout`, 2:2 | draw, the penalty shootout shown separately | — |
| R2 | Match without xG | cup, no `expectedGoals` in the stats | a dash, average only over matches with xG | — |
| R3 | Player has left | in the lineups, in Fantasy status `u` | not in the expected lineup, separate line | — |
| R4 | Regular player unavailable | injury or suspension | a replacement in the same position in the lineup | no replacement — fewer than 11 and a warning |
| R5 | Official lineup is out | 11 starters in the source | comparison with the regular lineup | — |
| R6 | No lineup yet | empty list | expected lineup, marked as expected | — |
| R7 | Premier League newcomer | few matches in the sample | strength close to the league average | — |
| R8 | Source unavailable | network error, HTTP 5xx | — | stop, naming the source, files unchanged |
| R9 | Agent adjustment out of bounds | factor outside 0.85–1.15 | — | rejection with explanation |

</frozen-after-approval>

## Code Map

- `personal-health/AGENTS.md`, `docs/architecture.md`, `docs/rules/` -- the pattern to follow: entry point, split into modules, one file per rule
- `personal-health/docs/check_links.py` -- link check, take it with a different list of folders
- `time-in-status/AGENTS.md` -- the pattern to follow: `AGENTS.md` in every module, documentation index as a table
- Premier League API `sdp-prem-prod.premier-league-prod.pulselive.com` -- `v2/matches?team&season` (all competitions), `v3/matches/{id}/lineups`, `v3/matches/{id}/stats`, `v1/matches/{id}/events`, `v5/competitions/8/seasons/{y}/standings`
- Premier League Fantasy `bootstrap-static` -- status, news, xG, xA. `teams[].code` = club id, `elements[].code` = player id in the Premier League API

## Tasks & Acceptance

**Execution:**
- [x] `services/match_data/` -- cached requests, list of clubs, normalised matches, tables, lineups
- [x] `services/team_docs/` -- three generated team files: seasons, form, squad
- [x] `services/forecast/` -- model, check on past seasons, pre-match data
- [x] `services/test_*.py` -- R1–R9
- [x] `docs/sources.md`, `docs/architecture.md`, `docs/project-context.md`, `docs/rules/*`, `docs/templates/*` -- context
- [x] `services/forecast/run.md`, `services/forecast/agents/*`, `.claude/agents/*` -- forecast procedure and roles
- [x] `docs/teams/newcastle-united/`, `docs/teams/manchester-city/` -- description of two teams
- [x] `forecasts/` -- forecast for 26.12.2026

**Acceptance Criteria:**
- A1: WHEN `python3 -m services.teams --refresh <team>` is run, the system shall overwrite three data files and not touch the description written by the agent.
- A2: The system shall show, for each of six seasons, position, points, goals and home and away separately, and these numbers shall match the count from the matches.
- A3: WHEN `python3 -m services.forecast <home> <away>` is run, the system shall show probabilities, form, absences, lineups and head-to-head matches.
- A4: The backtest shall show the model's accuracy on seasons not used to fit the parameters, next to a simple baseline.
- A5: The docs shall have no broken links.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop to approve the plan.

## Plan Change Log

## Review Triage Log

Quick review, 26.12.2026, one independent reviewer, 20 findings: high 2, medium 10, low 8, all fixed. Outside the list, an API request limit (HTTP 429) was found during checking; longer pauses added.

| Finding | Verdict | Fix |
|---|---|---|
| An empty lineup saved before the match stayed in the cache forever | high | The cache is permanent only if the copy was saved after the data was final, there is a test |
| Documentation was not generated for teams that missed Premier League seasons | high | Such seasons are skipped and named, checked on 12 other clubs |
| A forecast could be made after kick-off | medium | Refusal with the start time, there is a test |
| Two teams: the first already overwritten when the second failed | medium | All teams are prepared first, there is a test |
| A backup goalkeeper from the cups did not make the expected lineup | medium | Candidates from all competitions, order by the Premier League, there is a test |
| The forecast linked to Yahoo, which is closed to robots | medium | Removed along with dave.sport, both on the banned list |
| Forecast sources missing from sources.md | medium | Only the listed ones remain |
| Wissa and Dedic absences without a source | low | Added |
| Nobody had checked season figures against the matches | medium | Reconciliation in `seasons.md`, points deductions explained |
| Competitions missing from the source were not named | medium | "Gaps" section and a link from the team file |
| The ⚠ mark is wrong after the 19th round | low | Applies only up to 19 Premier League matches |
| Failure at the start of the season | low | Clear message instead of an error |
| `backtest` without a message about the source | low | Added |
| The verification command in the plan does not work | low | Fixed |
| Agent description is invalid YAML | medium | Quotes |
| The expected lineup accuracy cannot be reproduced | medium | `backtest --lineups` |
| Weak newcomer test | low | Bounds 0.8–1.25 after one ordinary win |
| Haaland's share of goals 37% instead of 36% | low | Fixed, the denominator in the code too |
| City's away form "gradually weakening" — untrue | medium | Rewritten from the figures |
| The average number of changes is not visible in the files | low | A line in `squad.md` |

## Design Notes

**Figures separate from conclusions.** `seasons.md`, `form.md`, `squad.md` are written by the code. The team's `README.md` is written by the agent and links to them. A pre-match update will not erase the analysis.

**Model.** Poisson goals. Each team's attacking and defensive strength is calculated from Premier League matches with an opponent adjustment, recent matches weigh more. A team's separate home and away multiplier is pulled towards the average, because 19 matches a season give a lot of noise. Cups and Europe do not go into strength: the model does not know the strength of opponents from other leagues. The agent accounts for them through form.

**Agent adjustment.** The model does not see lineups. The agent changes expected goals by a multiplier of 0.85–1.15 per team and writes the reason. The limit stops a single news story from overturning the forecast.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_forecast` -- expected: OK
- `python3 -m services.forecast.backtest` -- expected: the model is more accurate than the baseline
- `python3 -B -m services.checks.links` -- expected: links are working
