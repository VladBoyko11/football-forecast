---
title: 'Three more teams: Manchester United, Nottingham Forest, Chelsea'
type: feature
ticket: ''
created: '2026-12-27'
status: built
baseline_revision: 'NO_VCS'
route: 'full'
route_source: 'auto'
risk: 'low'
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, docs/rules/team-docs.md, docs/rules/morale.md, docs/rules/coach.md, docs/sources.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** only two teams out of twenty are described. For the others the agent has only figures, with no description, morale or coach career.

**Approach:** go through the "New team" rule for three clubs with the same roles and templates as for the first two.

**Success signal:** the three team folders have the same structure as the first two, and the description shows the lineup, key players, formation, coach, mood and absences.

## Boundaries & Constraints

**Always:**
- The structure follows `docs/templates/team/` exactly.
- Every fact outside the data has a link to an outlet from `docs/sources.md` that is open to Anthropic's robots.
- Every figure in the description matches the file it links to.
- Gaps are named: seasons outside the Premier League, matches without a formation, unavailable sites.

**Never:**
- Do not make match forecasts: Vladislav said they are not needed.
- Do not change the model's numbers or rules.
- Do not quote the Nottingham Forest site: its `robots.txt` is closed to Anthropic's robots.

## Requirements

- R1: The system shall have all template files for each of the three teams, with no placeholders in the text.
- R2: The `morale.json` shall have 10 news stories from the last year, selected according to the rule.
- R3: The `coach.json` shall describe the current coach and all of the coach's senior teams.
- R4: The team's `README.md` shall name the regular lineup, key players, defensive line, formation, coach, mood and absences with links to the files.
- R5: The list of teams shall lead to all files of the five teams.
- R6: IF a data page shows an error or a blank where data exists, THEN the code shall be fixed for all teams, not for one.

</frozen-after-approval>

## Tasks & Acceptance

**Execution:**
- [x] `docs/teams/{manchester-united,nottingham-forest,chelsea}/*.md` -- data pages, reviewed for errors
- [x] `docs/sources.md` -- club sites and new outlets
- [x] `docs/teams/*/morale.json` -- three teams
- [x] `docs/teams/*/coach.json` -- three coaches
- [x] `docs/teams/*/README.md` -- three descriptions
- [x] `docs/teams/README.md`, `AGENTS.md` -- list and links

**Acceptance Criteria:**
- A1: WHEN `services.team_docs.structure` is run, the check shall confirm the same structure for five teams.
- A2: WHEN `--check` is run for the morale and coach of each of the three teams, the check shall pass.
- A3: The `docs/check_links.py` shall find no broken links.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop for approval.
- At the same time another tool was adding Coventry City, Crystal Palace and Arsenal under the plan `plan-coventry-palace-arsenal.md`. The folders do not overlap, shared code was edited only in targeted places.
- The agents found defects common to all teams. Fixed in the code: key players with a few minutes, compressed `robots.txt`, labels of the expected lineup and holding midfield, different positions in the absence tables, match count next to "above expected", coach formations tied on count.

## Plan Change Log

## Review Triage Log

Quick review, 20 findings, 27.12.2026. The figures in the descriptions matched the files, the remarks concerned code and overly strong conclusions. High 2, medium 11, low 7, all fixed.

| Finding | Verdict | Fix |
|---|---|---|
| Players with a few minutes took places in the top five and top three key players | high | The minutes threshold applies before selection, test. Ndoye was added at Forest, Martínez at Chelsea |
| A match on the day of the coach description was not counted as new | high | Counted from the day of the description, test |
| United: Shaw in the centre supposedly because of injuries | medium | Both of Maguire's partners named |
| United: incomplete list of those playing worse | medium | Added Yoro, Mount, Fernandes |
| United: "Lammens's mistakes are discussed weekly" | medium | Removed, Sesko named |
| United: "high defensive line" without a source | medium | Removed |
| Forest: "fifth coach in a year" as of December | medium | Tied to the day of appointment; there have been three coaches in 2026 |
| Forest: opponent possession supposedly an advantage | medium | Replaced with figures from `tactics.md` |
| Forest: a pairing with Yates was counted as "without McAtee" | low | Named the match where both played |
| Chelsea: "João Pedro changes the whole team" | medium | Added xG, 1.50 against 1.43, and the sample size |
| Chelsea: Estêvão and Hato left out of those who improved | medium | Added |
| Chelsea: Palmer's 5.9 among those dragging the team down | medium | Separately, in the middle |
| Chelsea: the win over Dortmund forgotten | low | Added |
| Chelsea: the Club World Cup not named | medium | Added, with the data gap |
| Chelsea: 19 shots against 9 without the opponent's sending-off | medium | Added |
| Chelsea: "harder against 4-2-3-1" not confirmed | low | Removed |
| Conclusions on the United and Chelsea coaches too long | low | Five sentences each |
| Chelsea: a news headline of 13 words | low | Shortened |
| Lacroix "because of injury" | low | The reason is that the player lost a starting place |
| Gaps in the trophy names | low | Link to the source gaps |

## Verification

**Commands:**
- `python3 -m services.teams.structure` -- expected: the structure is the same, 5 teams
- `python3 -B -m services.checks.links` -- expected: links are working
- `python3 -m services.model.morale <team> --check`, `python3 -m services.model.coach <team> --check` -- expected: the files are correct
- tests of six modules `services/test_*.py` -- expected: OK
