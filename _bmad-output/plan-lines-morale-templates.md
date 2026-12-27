---
title: 'Units across the whole season, team morale, file templates'
type: feature
ticket: ''
created: '2026-12-27'
status: built
baseline_revision: 'NO_VCS'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, docs/architecture.md, docs/sources.md, docs/rules/team-docs.md, docs/rules/context-editing.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the documentation has only the last six lineups, so it is not visible how often a defensive line plays. There is no data at all on team morale. The structure of team files is described for only one of them.

**Approach:** a separate file with lineups and units for all official matches of the season. An agent that picks the 10 most important news stories of the year and rates morale by our criteria. A templates folder with every team file and a check that the teams match it.

**Success signal:** from the Manchester City files one can answer how many times and with what result each defensive line has played and what the morale of the key players is, with a source for every news story.

## Boundaries & Constraints

**Always:**
- Units are counted across all official matches since the start of the season.
- Exactly 10 news stories from the last 365 days, each with a date, link and explanation of why it matters.
- Criteria, weights and scale are described in one rule, the same for all teams. The code calculates the total.
- The rating concerns play and work: contract, role, results, public statements.
- Both teams have the same set of files and sections, as in the templates.

**Never:**
- Do not assess mental health, do not write about private life unless the player has spoken about it publicly.
- Do not take news from sites closed to Anthropic's robots.
- Do not change forecast numbers because of morale: it cannot be tested on past matches.
- Do not describe the other 18 teams in this change.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Same back four, different places | the two central players swapped sides | one line | — |
| R2 | Three defenders | 3-4-2-1 | a line of three, on a separate row | — |
| R3 | No news file | new team | page with the same sections and "not yet rated" | — |
| R4 | Nine news stories, an old date, an outside site, impact out of bounds | agent input file | — | rejection with a list of errors, files unchanged |
| R5 | Player without past seasons | newcomer | the level criterion is 0, marked | — |
| R6 | Team structure does not match | a file or section is missing | — | the check names the file and section |
| R7 | Team without European competitions | Coventry | the same sections with an explanation | — |
| R8 | News older than 30 days | not updated for a long time | "out of date" mark | — |

</frozen-after-approval>

## Code Map

- `services/match_data/squads.py:Lineup` -- the starting eleven comes in formation order, rows are rebuilt from `formation`
- `services/team_docs/squad.py:lineups_table` -- move into the new `lineups.md` for the whole season
- `services/team_docs/__main__.py:PAGES` -- add `lineups.md`, `morale.md`
- `services/model/ratings.py:league_ratings` -- player level against past seasons
- `docs/templates/team.md` -- becomes `docs/templates/team/README.md`
- `docs/check_links.py:EXAMPLES` -- do not check templates for links

## Tasks & Acceptance

**Execution:**
- [x] `services/team_docs/lineups.py` -- units and all lineups of the season
- [x] `services/model/morale.py`, `services/team_docs/morale.py` -- criteria, input file check, page
- [x] `services/match_data/robots.py` -- whether a site permits itself to be read
- [x] `docs/rules/morale.md`, `services/forecast/agents/morale-analyst.md`, `.claude/agents/morale-analyst.md` -- rule and agent
- [x] `docs/templates/team/` -- template for each file, `services/team_docs/structure.py` -- check
- [x] `docs/teams/*/morale.json` -- news for two teams from the agent
- [x] `docs/teams/*/README.md` -- update after the 26.12.2026 match
- [x] `services/test_*.py` -- R1–R8

**Acceptance Criteria:**
- A1: The `lineups.md` shall show all matches of the season and, for each defensive line, the number of starts, results and goals conceded.
- A2: WHEN the agent has saved `morale.json`, the system shall calculate the rating of each key player and of the team according to the rule.
- A3: WHEN `python3 -m services.team_docs.structure` is run, the check shall pass for both teams.
- A4: WHEN a new team is added, the system shall create all files with the same sections, and the description and news from the template.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop for approval.

## Plan Change Log

## Review Triage Log

Quick review, 27.12.2026, one independent reviewer, 22 findings: high 3, medium 12, low 7. All fixed.

| Finding | Verdict | Fix |
|---|---|---|
| Judgements on news outside the ten without links | high | `url` field, the check fails without it |
| A wrong player name disappeared silently | high | `--check` names unknown names |
| A broken `morale.json` stopped the forecast | high | The forecast is calculated, the section reports the error |
| Only eight defensive lines shown | medium | All defensive lines and central defence |
| Newcomer without past seasons not marked | medium | "0, nothing to compare with" |
| No tests for R5 and R7 | medium | Added |
| `morale.json` is not checked or mentioned for a new team | medium | Structure check and a generator hint |
| The usual level of Premier League newcomers was calculated from the Championship | medium | Premier League seasons only, otherwise 0 |
| Wrong types in the agent file caused a crash | medium | Error description instead of a crash |
| Review date in the future | medium | Rejection |
| `robots.txt` with `*` was read as open | medium | Own parsing with the asterisk and the longest rule |
| Banned outlets at other addresses | medium | `nytimes.com`, all `transfermarkt.*` |
| Four outlets not in the list of sources | medium | Added after checking |
| Minimums for news selection were not checked | medium | Three about players, three from the last 90 days |
| `run.md` did not update the page after the agent | medium | Repeat step 1 |
| Forecast template without mood and units | low | Added |
| `.DS_Store` broke the structure check | low | Hidden files are skipped |
| A role change of exactly 30 points was lost | low | Rounding |
| The name of the state did not match the number shown | low | Based on the rounded number |
| Barnes 0.44 instead of 0.45 | low | Fixed |
| FA Cup omitted | low | Four fronts |
| Contradiction in the rule about other outlets | low | One rule |

## Design Notes

**News separate from calculation.** The agent writes `morale.json`: news, impact, the ratings that cannot be calculated from data, and explanations. The code adds role, level of play and results, calculates the total and draws up `morale.md`. So the figures are the same for everyone, and after each round the page is updated without a new news search.

**Popularity of a news story.** Sources do not show view counts. Instead: how many different outlets wrote about it, and how much it changed the team.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_model services.test_forecast services.test_morale` -- expected: OK
- `python3 -m services.team_docs.structure` -- expected: the structure is the same
- `python3 -B docs/check_links.py` -- expected: links are working
