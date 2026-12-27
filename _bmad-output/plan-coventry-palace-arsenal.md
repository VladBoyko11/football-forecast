---
title: 'Profiles of Coventry City, Crystal Palace and Arsenal'
type: feature
ticket: ''
created: '2026-12-27'
status: built
baseline_revision: 'NO_VCS'
route: oneshot
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, docs/architecture.md, docs/rules/team-docs.md, docs/rules/coach.md, docs/rules/morale.md, docs/sources.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

The [list of teams](../docs/teams/README.md) has no profiles for three requested clubs, although the Premier League registry already contains their identifiers. Add the profiles following the [new team rule](../docs/rules/team-docs.md#a-new-team), without changing forecast calculations.

Done criterion: from the index, three descriptions open with conclusions on play, lineup, coach, mood and absences. All three folders have 11 pages and two validated JSON files.

</frozen-after-approval>

## Implementation Notes

A single documentation change. The [architecture](../docs/architecture.md#data-flow) already separates data retrieval, calculations and generation. Using the existing commands is enough.

1. Check the names in `services/match_data/clubs.py` and the source access rules in `docs/sources.md`.
2. Generate the pages in `docs/teams/coventry-city`, `docs/teams/crystal-palace`, `docs/teams/arsenal` one after another via `services.team_docs`. Check the seasons outside the Premier League and the sample sizes.
3. In each folder, prepare `coach.json` with the current coach's career and `morale.json` with ten verified events. Regenerate the pages after validation.
4. Fill in each `README.md` from the [template](../docs/templates/team/README.md), check the conclusions against the tables and mark source gaps.
5. Update `docs/teams/README.md` and `docs/project-context.md`, check navigation and completeness.

Input data and clarifications

- The Arsenal and Palace sites are open. The Coventry site does not permit reading, so it has been added to the exclusions in `services/match_data/robots.py` and the [list of sources](../docs/sources.md#excluded-sources).
- For Frank, we distinguish samples across all competitions and Premier League only. For Lampard, we state the number of Derby matches with a known formation. For Arteta, we separate the career formation from this season's.
- In `services/team_docs/tactics.py` we output "no data" for seasons without Premier League matches. In `services/match_data/matches.py` we mark UEFA finals as neutral. The shared set of competitions is also used by `services/match_data/europe.py`. Model parameters unchanged.
- Checks for the new cases in `services/test_model.py` and `services/test_match_data.py` reproduced the errors before the fix. The check for the excluded domain is in `services/test_morale.py`.

## Plan Change Log

## Review Triage Log

The independent Quick review raised three points. All fixed, none deferred.

| Level | Check | Result |
|---|---|---|
| medium | The semi-final at Wembley on 21.04.2024 was counted as a home game for a team outside the Premier League | `is_neutral` fixed, test added. For [Coventry](../docs/teams/coventry-city/head-to-head.md#manchester-united) and [United](../docs/teams/manchester-united/head-to-head.md#coventry-city) the draw appears only in the overall record. For United only this page was updated by the generator. |
| medium | Not visible that the 2023/24 season is missing from the Championship data | The [gap](../docs/sources.md#gaps) and its effect on the [Coventry overview](../docs/teams/coventry-city/README.md#five-seasons) are described. The `seasons.py` and `head_to_head.py` generators mark the data limits. |
| low | McNeil's place in the attacking list wrongly defined the player's exact role | The [Palace absences description](../docs/teams/crystal-palace/README.md#absences) separately names the likely front three and a possible centre-forward according to an outlet's report. |

## Verification

- `python3 -m services.model.coach <club> --check` and `python3 -m services.model.morale <club> --check` for each profile.
- `python3 -m services.team_docs.structure` and, separately, `team_problems` for the new folders. Before the changes, both JSON files were missing for Chelsea, Manchester United and Nottingham Forest.
- `python3 -B docs/check_links.py` should confirm that the pages are reachable.
- `python3 -B -m unittest discover -s services` checks the services.

On 27.12.2026 all checks passed. Each new folder has 11 pages and two JSON files. For the three clubs, 30 news stories, 43 player ratings and 10 coaching career spells were confirmed. The structure is the same across eight folders, 154 navigation files were checked, and team pages are no more than two clicks away. All 135 tests passed.
