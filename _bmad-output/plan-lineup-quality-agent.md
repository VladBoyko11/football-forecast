---
title: 'Lineup quality agent, regular lineup and key players in the template'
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
context: [AGENTS.md, docs/architecture.md, docs/rules/lineups.md, docs/rules/forecast.md, docs/rules/team-docs.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** when the lineup is announced, nobody says whether it is the regular one and whether everyone is playing in their own positions. The team files have neither a regular lineup with match counts nor a list of key players.

**Approach:** the code describes the regular lineup and key players in the team files according to the template. After publication, a separate agent compares the announced lineup with them, checks positions and explains the rating in the forecast analysis.

**Success signal:** for yesterday's match, the agent shows with one command how close to regular each team's lineup was, who played out of position and which key players were missing.

## Boundaries & Constraints

**Always:**
- The agent works only with a published lineup.
- For each of the eleven, it is visible how many matches of the season they have started.
- A player's position is checked against where they have actually started.
- The regular lineup, each player's matches and the key players are in the template and in every team.
- The lineup rating is part of the forecast analysis.

**Never:**
- Do not record what was gathered before a match in the team documentation.
- Do not invent ratings while there is no lineup.
- Do not change forecast numbers based on the lineup rating until testing on past matches shows a benefit.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | No lineup yet | empty list | "not yet published", no rating | — |
| R2 | Lineup is there, no formation | 11 starters without a formation | regular status and key players rated, positions "not checked" | — |
| R3 | Player out of position | a defender in attack | "unfamiliar" mark, lower rating | — |
| R4 | Neighbouring role | a right winger on the left | "related", small loss | — |
| R5 | Little data on a player | fewer than 3 starts in total | "little data", does not lower the rating | — |
| R6 | Reserve lineup | cup, 9 changes | low rating, list of absent regulars | — |
| R7 | Regular player injured | Fantasy status | the reason is injury, not the coach's choice | — |
| R8 | Rare formation | unknown rows | positions not checked instead of a crash | — |

</frozen-after-approval>

## Code Map

- `services/match_data/lines.py:formation_rows` -- rows of the formation, right to left; the player's role comes from this
- `services/match_data/squads.py:match_formations`, `parse_lineup` -- raw lineup, add the bench
- `services/team_docs/lineups.py` -- the "Regular lineup" and "Key players" sections go here
- `services/forecast/prediction.py:choose_lineup` -- where it is visible that the lineup is official
- `services/forecast/brief.py` -- section in the forecast
- `services/forecast/agents/lineup-analyst.md` -- existing role on absences before publication, do not duplicate

## Tasks & Acceptance

**Execution:**
- [x] `services/match_data/positions.py` -- roles by formation, a player's role history
- [x] `services/model/lineup_quality.py` -- regular lineup, key players, rating, command
- [x] `services/model/checks.py` -- whether the rating makes the forecast more accurate
- [x] `services/team_docs/lineups.py`, `docs/templates/team/*` -- new sections
- [x] `services/forecast/agents/lineup-rater.md`, `.claude/agents/lineup-rater.md`, `run.md` -- agent
- [x] `docs/rules/lineups.md`, `docs/rules/forecast.md` -- criteria and place in the forecast
- [x] `services/forecast/brief.py` -- "Lineup quality" section
- [x] `docs/teams/*` -- update both teams
- [x] `services/test_lineup_quality.py` -- R1–R8

**Acceptance Criteria:**
- A1: The `lineups.md` of each team shall have the regular lineup with position, starts there, matches this season and a backup option.
- A2: The `lineups.md` shall name the key players and the reason for each.
- A3: WHEN the lineup is published, `python3 -m services.model.lineup_quality <home> <away>` shall show the rating, each starter's share of matches and their position.
- A4: The brief shall contain the lineup rating when the lineup is official.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop for approval.
- Before the code, 747 Premier League matches were checked. The share of regular players and playing in their own positions did not improve the forecast on new seasons, so they go into the analysis, not the numbers.

## Plan Change Log

- 27.12.2026, after a trial of the agent on the 26.12 matches and a review. Finding: the regular lineup lost the most frequent players, and the reserves got too high a rating. Changed: the lineup is picked from starts over the whole season, regular status takes into account the share of regular players, a "familiar" position appeared, weights 50/30/20. Keep: rating of a published lineup only and no records in the team documentation.

## Review Triage Log

Agent trial, 11 remarks, and Quick review, 17 findings, 27.12.2026. Some overlapped. High 3, medium 9, low 5, all fixed.

| Finding | Verdict | Fix |
|---|---|---|
| The regular lineup lost players with two roles | high | Best selection by the season's starts, test |
| Reserves in their own positions got 6 out of 10 | high | New regular status, weights and bounds, test |
| The benefit of the rating was not reproduced by code | high | `checks` fits the weight on 2024/25 and tests it on newer ones |
| `--last` only for one team, the role did not know about it | medium | A pair or one team, a step in the role |
| `--last` took current injuries | medium | Injuries are not shown, a caveat in the heading |
| The reason for being on the bench hid an injury or doubt | medium | Both shown |
| "Everyone in their own position" when data is lacking | medium | Those with little data are named |
| Two meanings of the word "regular" | medium | "Started recently" for six matches |
| Threshold for "own" position too soft | medium | "Familiar" position, 0.85 |
| Not visible who took whose place | medium | "Who is in the regulars' places" line |
| Match counts only for the eleven | medium | "Other players" table |
| The check measured something different from the rating | medium | Same weights and position scale, key players stated as untested |
| Roles in 3-1-4-2 and 4-1-2-1-2 | low | Fixed, test |
| Unknown formation: wrong reason, possible division by zero | low | Separate text, no rating, test |
| The score in the heading hinted at the result | low | Removed |
| The `lineup-analyst` description overlapped with the new role | low | Only before publication |
| "On the bench" reasons and sources for them | low | Rule in the role, list of outlets |

## Design Notes

**Roles.** Nine: goalkeeper, right, central and left defender, central midfielder, right winger, attacking midfielder, left winger, striker. The role follows from the row of the formation and the place in it. A position is own, familiar, related or unfamiliar according to starts over three seasons.

**Rating from 0 to 10.** 50% regular status, 30% key players, 20% positions. Weights and bounds were changed after the agent trial and the review.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_model services.test_forecast services.test_morale services.test_lineup_quality` -- expected: OK
- `python3 -m services.model.lineup_quality newcastle-united --last` -- expected: rating of yesterday's lineup
- `python3 -m services.team_docs.structure` -- expected: the structure is the same
