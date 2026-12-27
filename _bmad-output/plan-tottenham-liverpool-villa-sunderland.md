---
title: 'Profiles of Tottenham, Liverpool, Aston Villa and Sunderland'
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
context: [AGENTS.md, docs/rules/team-docs.md, docs/rules/data.md, docs/rules/coach.md, docs/rules/morale.md, docs/sources.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The [list of teams](../docs/teams/README.md) has no profiles for Tottenham, Liverpool, Aston Villa and Sunderland, so a forecast of their matches has nothing to rest on.

**Approach:** Add four profiles following the [new team rule](../docs/rules/team-docs.md#a-new-team), without changing forecast calculations. Done when four full descriptions open from the list and the structure, link, `coach.json` and `morale.json` checks pass.

</frozen-after-approval>

## Implementation Notes

Oneshot route: the change consists of documentation written by the existing code and existing roles. The only code is the list of closed sites.

1. Generate the data for four teams via `services.team_docs`, one after another, because the API limits the request rate.
2. Check the official sites. Tottenham and Liverpool are open. The Aston Villa (`avfc.co.uk`) and Sunderland (`safc.com`) sites are closed to Anthropic's robots, so they go into `services/match_data/robots.py` and the [exclusion list](../docs/sources.md#excluded-sources).
3. For each team, one subagent performs the coach-analyst, morale-analyst and team-analyst roles in turn. Only the main agent changes shared files.
4. Update `docs/teams/README.md`, `docs/project-context.md` and check everything together.

Clarifications during the work

- In `services/match_data/matches.py`, Ukrainian names were added for La Liga, the Copa del Rey, League One and the Football League Trophy: they appeared in the profiles of Emery, Iraola and Sunderland. In the [coach rule](../docs/rules/coach.md#what-is-in-the-data), the statement that there are no other leagues was corrected.
- The source has only one UEFA Super Cup, from 2024. The gap is recorded in [sources](../docs/sources.md#gaps) and in the Tottenham and Aston Villa descriptions.
- The list of closed sites is checked by `services/test_morale.py`.

## Plan Change Log

## Review Triage Log

The Quick review raised eight remarks. All confirmed, all fixed, none deferred.

| Level | Remark | Evidence and action |
|---|---|---|
| medium | The coach rule named La Liga as the only other league | `sunderland/seasons.md` has League One 2021/22. Wording fixed |
| medium | Not all UEFA Super Cups in the gaps, notably Tottenham's 2025 match | The cache has only 2024. Sources and the Tottenham description supplemented with a link to UEFA |
| medium | Aston Villa: "Liverpool a point higher" | The tables show 30 and 28 points. Corrected to two |
| low | League One and the Football League Trophy in English | Names added to `COMPETITIONS` |
| low | Barkley "dropped out of the starting eleven" | Started on 26.12.2026. Now "rarely started" |
| low | "Solanke's first goals" | Already has three. Now "new goals" |
| low | Tottenham "started without wins" | Won in the EFL Cup on 26.08.2026. Added "in the Premier League" |
| low | Salah's name in Cyrillic | Written in Latin script |

## Verification

- `python3 -m services.model.coach <team> --check` and `python3 -m services.model.morale <team> --check` — no errors for four teams.
- `python3 -m services.team_docs.structure` — the structure is the same.
- `python3 -B docs/check_links.py` — all links are live.
- `python3 -B -m unittest discover -s services` — all tests pass.

On 27.12.2026 all checks passed after the fixes.
