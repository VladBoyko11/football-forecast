---
title: 'Player ratings, style, head-to-head meetings, navigation and an exact forecast'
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
context: [AGENTS.md, docs/architecture.md, docs/sources.md, docs/rules/forecast.md, docs/rules/context-editing.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the forecast gives percentages instead of an answer, does not take player ratings or style into account, and the agent takes a long time to find the right file.

**Approach:** a rating of every player over five seasons and the current one, separate files on formations and styles, the history of head-to-head meetings in the team folder, linking modelled on time-in-status. The forecast gives one result: who wins, the score, the total goals.

**Success signal:** to the request "forecast for Newcastle – Manchester City" the agent replies with the winner, score and total goals without percentages, and every argument has a link to a project file.

## Boundaries & Constraints

**Always:**
- Head-to-head meetings: over five completed seasons and the current one, all official competitions.
- Player rating: each of the five seasons, this season, the difference, the final rating. It lives in the team folder.
- Formations and styles have separate files with a description and data on which of them is stronger.
- Style, squad rating and head-to-head meetings are part of the analysis of every forecast.
- The agent's answer: winner or draw, exact score, total goals. No percentages unless asked for.
- Winner, score and total goals do not contradict one another.
- Only factors tested on past seasons affect expected goals. The agent shows the rest and says that they changed nothing.

**Never:**
- Do not promise that the forecast will come true. How often it has come true is recorded in the documentation.
- Do not invent a rating for a player without Premier League matches.
- Do not change the forecast after kick-off.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | There is a favourite | 1.3 : 1.9 | away win, score and total goals consistent | — |
| R2 | Evenly matched and low-scoring | 0.6 : 0.6 | a draw is possible as a verdict | — |
| R3 | Player without Premier League history | arrived in the summer | dashes for past seasons, rating from this season, low reliability | — |
| R4 | Player with no minutes at all | substitute | not in the table, named on a separate line | — |
| R5 | No chance creator | Haaland not in the starters | expected goals lower, the reason stated | — |
| R6 | Unknown lineup formation | rare pair of formations | impact close to zero | — |
| R7 | Same formations | 4-2-3-1 against 4-2-3-1 | zero impact | — |
| R8 | Opponents have not met | league newcomer | stated as such | — |
| R9 | Documentation file with no links to it | a new `.md` | — | the link check fails with the file name |

</frozen-after-approval>

## Code Map

- `services/forecast/model.py`, `backtest.py` -- move to `services/model`, since the documentation generators will use them too
- `services/forecast/brief.py:head_to_head` -- already counts head-to-head matches, move the shared part into `match_data`
- `services/match_data/source.py:fetch` -- cache, add CSV
- `services/team_docs/__main__.py:PAGES` -- new pages are added here
- `docs/check_links.py` -- add a check that every file is reachable from `AGENTS.md`
- New source: [vaastav/Fantasy-Premier-League](https://github.com/vaastav/Fantasy-Premier-League), MIT, `players_raw.csv` and `merged_gw.csv` by season

## Tasks & Acceptance

**Execution:**
- [x] `services/model/{goals,ratings,formations,styles,verdict}.py` -- calculations
- [x] `services/model/{backtest,checks}.py` -- check that only useful things were added
- [x] `services/team_docs/{ratings,tactics,head_to_head}.py` -- new team pages
- [x] `services/tactics_docs/` -- `docs/tactics/formations.md`, `styles.md`
- [x] `docs/tactics/**` -- descriptions of formations and styles
- [x] `services/forecast/brief.py`, `__main__.py` -- verdict first, squad and formations in the calculation
- [x] `docs/rules/*`, `docs/templates/*`, `services/forecast/run.md`, roles -- new rules
- [x] `AGENTS.md`, `docs/README.md`, team descriptions, `docs/check_links.py` -- navigation
- [x] `services/test_*.py` -- R1–R9
- [x] description of two teams and the forecast for 26.12.2026 -- update

**Acceptance Criteria:**
- A1: WHEN `python3 -m services.teams --refresh <team>` is run, the system shall write six team data files.
- A2: WHEN `python3 -m services.forecast <home> <away>` is run, the system shall first show the winner, score and total goals without percentages.
- A3: The `services.model.checks` shall show accuracy with and without each new factor on the same matches.
- A4: From `AGENTS.md`, the agent shall reach any fact about a team in no more than two links.

## Implementation Notes

- Vladislav ordered the plan and the implementation in a single request, so there was no separate stop for approval.
- Before the code, it was checked what has predictive power. A lineup without chance creators and formations do. The overall squad rating, head-to-head matches and a player's last five matches do not.

## Plan Change Log

- 26.12.2026, after the review. Finding: the agent's adjustment contradicted the boundary "only tested factors have an effect". Changed: the fourth calculation step was removed, team strength is calculated 70% from xG. Keep: the order of steps "strength, lineups, formations" and a verdict that the agent does not change.

## Review Triage Log

Quick review, 26.12.2026, one independent reviewer, 18 findings: high 3, medium 9, low 6. All fixed.

| Finding | Verdict | Fix |
|---|---|---|
| "Better than before" compared a raw rating with one pulled towards the average | high | Both sides are calculated the same way, threshold 0.4, test for a strong consistent player |
| The agent adjustment of 0.85–1.15 was not tested on data | high | Removed. Instead, xG in the model and a `--without` flag |
| A team's home and away multiplier added no accuracy | medium | Tested again after adding xG: it helps a little on the fitting set, kept, as Vladislav asked |
| The forecast did not say what had changed nothing | medium | Two lists in the forecast file, a note in the command output |
| Untrue phrase about chance creators | medium | Clarified: only those who usually start |
| An incomplete lineup was passed off as usual | medium | "Lineup not compared", test |
| An unknown formation was explained wrongly | medium | Separate explanation, test |
| Head-to-head meetings did not name the source gaps | medium | Link to the gaps |
| Matches on neutral ground were counted as home games | medium | Determined by stadium, test |
| In formations, "Matches" counted teams, not matches | low | "Appearances", mirror matches are not included in the deviation |
| `model` went to the network itself | low | Request moved to `match_data` |
| Some numbers cannot be reproduced | medium | All are calculated by `services.model.checks` |
| The lineup check did not match how it is used | medium | Same minimum, 5 previous lineups |
| The formation check saw matches from the same day | high | Updated once per matchday |
| Possible failure if the cache updated midway | low | One list of matches for the whole calculation |
| Unclear names of players without a rating | low | Full names, "no minutes since 2021/22" |
| Outdated number of requests | low | Updated |
| The link check did not hold the two-click limit | low | Added, for team pages |

## Design Notes

**Rating.** The basis is BPS, Fantasy points for all of a player's actions in a match, per 90 minutes. BPS rules have changed, so each season is compared with its own average for the position: 6.5 is an average first-team player, 0.6 is one standard deviation. The final rating is an average weighted by minutes, each older season weighs 0.7 of the next one, few minutes means closer to 6.5.

**Lineup in the forecast.** The sum of xG+xA per 90 minutes of the eleven starters is compared with the team's last ten lineups. Expected goals are multiplied by exp(0.22 × difference).

**Formations.** For each pair of formations, the average deviation of the goal difference from what the model expected over three seasons is taken, pulled towards zero when there are few matches.

**Verdict.** The most likely result, then over or under 2.5, then the most likely score that fits both. On the test seasons this gave better total goals than simply the most frequent score.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_model services.test_forecast` -- expected: OK
- `python3 -m services.model.checks` -- expected: lineups and formations no worse than the model without them
- `python3 -B -m services.checks.links` -- expected: links are working, no unreachable files
