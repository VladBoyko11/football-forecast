---
title: 'Coach profile: formations across the career and now, results against Premier League clubs'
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
context: [AGENTS.md, docs/architecture.md, docs/sources.md, docs/rules/team-docs.md, docs/rules/forecast.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** style is described per team, not per coach. After a change of coach, the team's past seasons say nothing about that coach's formations and results.

**Approach:** modelled on the players, a coach file in each team. The code gathers all of the coach's matches that the source has, by coach identifier, at any club. The agent adds the career where there is no data, the style and a conclusion with links.

**Success signal:** the Manchester City and Newcastle files show which formations Maresca and Jaissle used at each club and use now, and what results each has against every Premier League club.

## Boundaries & Constraints

**Always:**
- Results are counted by coach, not by club: matches before and after the coach are not included.
- The career covers all senior teams the coach has managed. Where there is no match data, that is stated.
- The formation from the data and the formation according to an outlet are kept separate.
- Every fact from the agent has a link to a permitted page.
- The structure is the same for all teams and is in the template.
- The coach profile is part of the forecast analysis.

**Never:**
- Do not present part of a career as the whole.
- Do not change forecast numbers on account of the coach without testing on past matches.
- Do not describe the coaches of the other 18 teams in this change.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Several clubs | Chelsea and City | matches from both, only with this coach on the team sheet | — |
| R2 | Club without data | Al-Ahli | career row with the formation according to the source, "not in data" | — |
| R3 | Match without a formation | some European competition matches | the result counts, the formation does not, the number of such matches is stated | — |
| R4 | Coach changed | agent file about the predecessor | the description is not used, and it is stated that it is about another person | — |
| R5 | No agent file | new team | Premier League club data is there, agent sections say "not yet described" | — |
| R6 | Premier League club the coach has not played | league newcomer | named in the "not yet played" list | — |
| R7 | Error in the agent file | no link, false date, outside site | — | list of errors, files unchanged |

</frozen-after-approval>

## Code Map

- Premier League API: `v1/competitions/8/seasons/{y}/managers` -- who works where, `activelyManaging`; `v3/matches/{id}/lineups` -- `managers[].id` and the formation for each match; `v2/matches?team&season` -- matches of any club in the source
- `services/model/morale.py` -- the pattern to follow: agent file, check, page
- `services/model/formations.py:expected_history` -- expected goal difference, to calculate the contribution beyond team strength
- `services/team_docs/structure.py` -- the template and the teams must match

## Tasks & Acceptance

**Execution:**
- [x] `services/match_data/coaches.py` -- match coaches, club search, a coach's matches
- [x] `services/model/coach.py` -- `coach.json` check, totals, command for the agent
- [x] `services/team_docs/coach.py`, `docs/templates/team/coach.*` -- page and template
- [x] `docs/rules/coach.md`, `services/forecast/agents/coach-analyst.md`, `.claude/agents/coach-analyst.md` -- rule and agent
- [x] `services/forecast/brief.py`, `docs/rules/forecast.md`, `run.md` -- place in the forecast
- [x] `services/model/checks.py` -- whether a coach's results against a club predict anything
- [x] `docs/teams/*/coach.json`, team descriptions -- Maresca and Jaissle
- [x] `services/test_coach.py` -- R1–R7

**Acceptance Criteria:**
- A1: The `coach.md` shall show the coach's career formations alongside the formations at the current team.
- A2: The `coach.md` shall show this particular coach's results against every club in the current Premier League, wherever they were working.
- A3: WHEN the agent has saved `coach.json`, the check shall require a link for every career spell.
- A4: The brief shall have a section on both coaches and their head-to-head meetings.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop for approval.

## Plan Change Log

## Review Triage Log

Quick review, 17 findings, 27.12.2026. High 4, medium 9, low 4, all fixed.

| Finding | Verdict | Fix |
|---|---|---|
| A coach without a description lost clubs before 2024/25 | high | Spells are taken from Premier League team sheets, where the coach is always named since 2021/22, test |
| Departure dates from past clubs were invented | high | First and last matches, and labelled as such |
| Two spells at one club were counted twice | high | Exact dates, removal of duplicates, overlap check, test |
| A description with the wrong `team_id` for the current spell passed the check | high | Current club check, test |
| `--find` did not find a club by its full name | medium | Search by all names, competition 335 added, test |
| Links to outlets outside the list | medium | List extended, code checks outlets against `docs/sources.md`, test |
| Figures in the conclusion without links | medium | Links to `tactics.md` and `coach.md`, a step in the role |
| Figures in the conclusion go stale | medium | The page and the forecast state how many matches have passed since the description, test |
| Not visible that only cup matches were counted at Leicester | medium | "Competitions in data" column |
| Matches assigned by dates alone were counted silently | medium | Count shown on the page and in `--check`, test |
| Coach matched by surname | medium | `coach_id`, test |
| The forecast explained inaccurately why there was no description | medium | Separate cases for broken file, different coach, no description, test |
| Standard error on four matches too small | medium | The usual spread of a single match is taken into account, test |
| Spell date in the future, name not a string | low | Checks, test |
| The "Above expected" column counts fewer matches | low | Labelled "Premier League only", explanation in the rule |
| Arsenal "awkward" despite +0.25 | low | Both ratings named |
| R1, R5, R7 without tests | low | Added 10 tests |

## Design Notes

**Two sources of formations.** The Premier League source has the Premier League, English cups and European competitions, but no foreign leagues. There the agent names the formation from a publication, and it is a separate column in the table.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_model services.test_forecast services.test_morale services.test_lineup_quality services.test_coach` -- expected: OK
- `python3 -m services.model.coach manchester-city --check` -- expected: the file is correct
- `python3 -m services.team_docs.structure` -- expected: the structure is the same
