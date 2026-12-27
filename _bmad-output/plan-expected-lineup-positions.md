---
title: 'Expected lineup by position'
type: improvement
ticket: ''
created: '2026-12-27'
status: built
baseline_revision: 'NO_VCS'
route: 'oneshot'
route_source: 'auto'
risk: 'medium'
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, docs/rules/lineups.md, docs/rules/forecast.md, services/match_data/AGENTS.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the "Expected lineup" picks players by unit. So at Chelsea a full-back stands in for the suspended centre-back, and the order within a unit says nothing about the flank.

**Approach:** each place in the latest formation goes to someone who has started recently and plays there. The lineup is shown in rows of the formation, from right to left.

**Success signal:** on past matches across the whole league, no fewer players are guessed than before, and noticeably more of them are in the right place.

## Boundaries & Constraints

- Weights were chosen on the 2023/24 and 2024/25 seasons and tested on 2025/26 and 2026/27.
- Injured players, suspended players and those who have left do not make the lineup.
- If there are not enough players for a place, the page says so rather than putting in an unsuitable one.
- If the formation is unknown, the old selection by unit applies.
- A published official lineup stays as the source gave it.

## Requirements

- R1: The expected line-up shall give each place in the formation one available player who plays there or next to it.
- R2: WHEN the regular player for a place is unavailable, the expected line-up shall take someone who plays in that position, not the first in the unit.
- R3: The page and the brief shall show the lineup in rows of the formation from right to left.
- R4: The backtest shall count guessed players and guessed places across the whole league, the old way and the new.

</frozen-after-approval>

## Implementation Notes

- `services/match_data/analysis.py`: `fill_places` hands out the places, `fill_lines` remains for an unknown formation. `services/match_data/positions.py`: `role_fit`; `best_places`, `role_starts` and `POSITION_VALUES` were also moved here.
- The check now knows who was not on the team sheet. Without this, replacements for injured players were not checked, and the first weights wrongly seemed good.
- Weights were chosen on 2023/24–2024/25. On the newer seasons, 854 team lineups: 9.25 players out of 11 and 8.36 in their own place; by unit, 9.18 and 4.32.
- The weight of older matches was also tested: it is most accurate when each earlier one counts half as much.
- Before the official lineup is out, the forecast may change slightly, because the [lineup adjustment](../docs/rules/forecast.md#lineup) is calculated for these eleven.

## Review Triage Log

Quick review, 13 findings, 27.12.2026. High 3, medium 7, low 3, all fixed.

| Finding | Verdict | Fix |
|---|---|---|
| A player could be put in a place they had never played | high | Rejected for an unrelated role, the place is reported as empty, test |
| Incomplete lineups silently dropped out of the comparison | high | They are counted, their number is in the table, test |
| The old method had no figure for guessed places | high | Both methods side by side |
| Palmer, with 5 starts out of 6, disappeared without explanation | medium | A separate line about such players, test. Match weighting tested and kept |
| An empty place was not named, rows disappeared | medium | Rows remain, the place is named, test |
| The sides of the central players did not match their usual ones | medium | Ordered by usual side within the row, tests |
| An unknown formation was shown in rows | medium | By unit only, test |
| The unit rating in the forecast counted wide players in the wrong place | medium | A player takes the unit of their place |
| The check differs from what is on the pages | medium | Stated in the rule, the full version measured separately |
| The page explained the selection inaccurately | medium | New text with a link to the rule |
| `--lineups` crashed for a club outside the Premier League | low | Explanation instead of an error, test |
| "Matches" instead of lineups | low | Fixed |
| Unneeded imports after the move | low | Removed |

## Verification

- `python3 -m services.model.backtest --lineups` -- expected: no fewer players than with the old method, more places
- tests of six modules `services/test_*.py` -- expected: OK
- `python3 -m services.teams.structure`, `python3 -B -m services.checks.links`
