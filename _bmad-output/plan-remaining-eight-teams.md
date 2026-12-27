---
title: 'Profiles of the remaining eight Premier League teams'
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

**Problem:** The [list of teams](../docs/teams/README.md) has no profiles for Bournemouth, Brentford, Brighton, Everton, Fulham, Hull City, Ipswich Town and Leeds United, so a forecast of their matches has nothing to rest on.

**Approach:** Add eight profiles following the [new team rule](../docs/rules/team-docs.md#a-new-team), without changing forecast calculations. Done when the list has all 20 Premier League clubs and the structure, link, `coach.json` and `morale.json` checks pass.

</frozen-after-approval>

## Implementation Notes

Oneshot route: the change consists of documentation written by the existing code and existing roles. The only code at first was the list of closed sites; during the work a fix to lineups was added, see the clarifications. The repository has no commits yet, so `baseline_revision` is `NO_VCS`.

1. Generate the data for eight teams via `services.team_docs`, one after another, because the API limits the request rate.
2. Check the official sites. Brentford, Brighton, Ipswich and Leeds are open. Bournemouth, Everton, Fulham and Hull City are closed to Anthropic's robots, so they go into `services/match_data/robots.py` and the [exclusion list](../docs/sources.md#excluded-sources).
3. For each team, one subagent performs the coach-analyst, morale-analyst and team-analyst roles in turn. Only the main agent changes shared files.
4. Update `docs/teams/README.md`, `docs/project-context.md`, refresh `docs/tactics` and check everything together.

Clarifications during the work

- Brighton is the only Premier League club in this season's Conference League. The source gives no formation there, and `parse_lineup` treated the lineup as empty: starts, minutes, goals and "Role" were understated. Now, without a formation, a start means the 11 players not marked as substitutes. There is a test, the gap is described in [sources](../docs/sources.md#gaps). This season the change affects only six Brighton matches. The forecast formulas are unchanged, but Brighton's input data became fuller: key players, "Role" and mood (6.7 → 6.9). The expected lineup stayed the same.
- In `services/match_data/matches.py`, the Ukrainian name of Europa League qualifying was added: it appears in the career of the Hull City coach.

## Plan Change Log

## Review Triage Log

Quick review: one lens, split between two reviewers with four teams each. 26 remarks: all confirmed and fixed, none deferred.

| Level | Remark | Evidence and action |
|---|---|---|
| medium | Europa League qualifying was counted among the main European competitions | `UEFA_COMPETITIONS` took everything starting with "UEFA ". Qualifying excluded |
| medium | The lineups page did not explain matches without a formation | `services/team_docs/AGENTS.md` requires an explanation. Added a sentence with the number of such matches |
| medium | The plan did not name the effect of `parse_lineup` on the forecast input data | Added to the clarifications |
| medium | Everton: in the conclusion the winless run started in the wrong place | After seventh place there was a win on 6 November. Now "since 23 November" |
| medium | Everton: "goals depend almost entirely on Barry" | 13 of 30 goals. Replaced with the figure |
| medium | Everton: the worst type of opponent not named | 0-1-3 against those strong at set pieces. Added |
| medium | Leeds: Farke's home and away without specifying competitions | The figures included the Championship. Now Premier League only, by season |
| medium | Leeds: the worst opposing formation is not 4-3-3 | 4-4-2 — 0-2-8. Added |
| medium | Fulham: play down the flanks presented as current | The Premier League article describes pre-season preparation; 12.5 crosses, 15th place. Both versions given |
| medium | Fulham: 4-3-3 presented only as a failure | On 21.11.2026 there was a 1:1 draw with Manchester City. Added |
| medium | Fulham: "awkward opponents with three defenders" | 2-0-0 against 5-4-1. Only 3-4-2-1 kept |
| medium | Ipswich: "only Crystal Palace are worse on chances" | True only for opponent xG. Clarified |
| medium | Hull City: two return dates for McBurnie | Both versions given |
| medium | Brentford: the Ajer – van den Berg pairing supposedly after Collins's injury | They first started together on 17 October, the knee injury was in November. Fixed |
| medium | Brighton: Mitoma "in January" | There is no return date. Fixed |
| low | Brighton: 15 starts against 11 on the right | These are starts in all positions; in this one it is 10 against 7 |
| low | Brighton: two versions on Ayari's contract | Conclusion aligned with the Goal news story |
| low | Bournemouth: "near the relegation zone" and "out of the zone" | By the matches of 10 October the team was 19th. Now "in the zone" |
| low | Bournemouth: difference in formations at Dortmund and Leipzig without explanation | Added |
| low | Brentford: Yarmoliuk is a "first-team player" | 8 starts out of 20. Now "rotation player" |
| low | Everton: Grealish "has just returned" | Has been starting since 29 November. Removed |
| low | Everton: the 2023/24 points deduction not mentioned | Added |
| low | Everton: not said how many matches lack a formation | Added 384 with a known formation and 11 of 190 in the first spell |
| low | Fulham: home −1.01 without a standard error | Added 0.60 |
| low | Hull City: pressing not checked against data | Added 3.3 tackles, 15th place |
| low | Coach conclusions of four teams too long, an extra style point for Everton | Cut to five sentences and five points |

## Verification

- `python3 -m services.model.coach <team> --check` and `python3 -m services.model.morale <team> --check` — no errors for eight teams.
- `python3 -m services.team_docs.structure` — the structure is the same.
- `python3 -B docs/check_links.py` — all links are live.
- `python3 -B -m unittest discover -s services` — all tests pass.
