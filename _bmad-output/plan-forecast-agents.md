---
title: 'Forecast agents with recent news and tactical fit'
type: feature
ticket: ''
created: '2026-12-28'
status: built
baseline_revision: '81805afddc1e65159f2afff9fd029f556c97475e'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, services/forecast/AGENTS.md, docs/rules/context-editing.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The forecast can reuse stale news and the tempo report alone cannot establish whether a side plays well in that rhythm with the selected players.

**Approach:** Give every role a model, refresh teams after matches and pass both teams' current evidence to the match analyst before the final call.

**Success signal:** A forecast uses a fresh morale review for each team and explains the likely tempo through results, formations and player roles on both sides.

## Boundaries & Constraints

**Always:** Use approved sources, dated evidence, English project text and the existing model's measured limits. Keep old reviews and forecasts readable. Serialize writes to the shared database and export.

**Never:** Invent missing news, count an event twice, rate a projected lineup as official or change a locked forecast.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| R1 | Review | 20 recent events and saved news | Rank archive separately and assess players after research | Reject duplicates and invalid sources |
| R2 | Existing data | Ten-story review | Read the original assessment and old links | Require the new format for a new save |
| R3 | Tactical fit | Home and away games this season | Show team-relative results by tempo and formation, with starter overlap | Name missing data and small samples |
| R4 | Post-match | Latest finished fixture | Refresh both clubs and review affected texts | Stop on unavailable data |
| R5 | Pre-match | Confirmed absences or published changes | Use the same starters for tactical fit and forecast | Recheck changed inputs before the call |

</frozen-after-approval>

## Code Map

- `services/forecast/run.md` directs agents. The forecast CLI produces a frozen report and does not invoke agents.
- `services/model/morale.py` validates and scores. `services/database/news.py` stores current and historical news. `services/database/texts.py` exports both.
- `services/forecast/tempo.py` uses `real_tempo`. Reuse `prediction.view_teams`, `positions` and the match IDs to compare current starters with past lineups.

## Tasks & Acceptance

**Execution:**
- [x] `.codex/config.toml`, `.codex/agents/`, `.claude/settings.json`, `.claude/agents/` -- configure the main agent and all seven roles.
- [x] `services/model/morale.py`, `services/database/news.py`, `services/teams/morale.py` -- select and validate recent and archive evidence, preserve historical reads.
- [x] `services/forecast/tempo.py` -- add venue and season comparisons, formation results and player fit.
- [x] `services/forecast/agents/`, `services/forecast/run.md` -- wire the post-match updater and mandatory morale and tactical handoffs.
- [x] `docs/rules/`, `docs/templates/`, `AGENTS.md`, `README.md` -- align rules, template and entry points.
- [x] `services/test_morale.py`, `services/test_forecast.py`, `services/test_database.py` -- exercise the matrix and verify compatibility.

**Acceptance Criteria:**
- When a forecast starts, the main agent shall call the morale analyst for each team even if a review already exists.
- When choosing tempo, the match analyst shall compare both sides against their own results and assess the proposed formation and players using the other agents' findings.
- When asked for a post-match update, the updater shall refresh the teams and coordinate the affected specialists.
- When a role starts, the host shall select its configured Astra, Sol or Opus model.

## Implementation Notes

The user requested planning and implementation together. Use the installed host models and the project's existing recent-news window.

The updater checks the league and both team schedules before importing results, even if a schedule was cached during the game. The tactical report and draft distinguish pending formations and incomplete lineups. Historical news retains its original subjects.

## Plan Change Log

## Review Triage Log

Quick review found eight issues. All were fixed and verified.

| Finding | Verdict | Resolution |
|---|---|---|
| R4 stale schedule could select an earlier match | high | Request fresh league and club schedules before the post-match import. |
| R1 backdated news omitted from search | medium | Insert unseen historical articles as inactive. |
| R1 event names optional on new drafts | medium | Require stable names and check saved coverage. |
| R1 health evidence missing | medium | Require a source for nonzero marks outside the selections. |
| R1 ineligible publishers accepted | medium | Restrict new stories and assessments to the approved news sources. |
| R2 historical validation changed | medium | Preserve the original checks for legacy reads. |
| R3 incomplete starter overlap | medium | Report missing overlap for partial lineups. |
| R5 fallback formation labelled official | medium | Show pending status in the draft and report. |

## Design Notes

Use the Codex model catalog for Astra and Sol, and the Claude Code Opus alias. Keep role instructions in one place. The recent window is 90 days. Rank distinct earlier evidence from the last year by absolute impact, coverage and date. Use the existing JSON and news tables.

## Verification

- `python3 -B -m unittest discover -s services` -- unit tests pass.
- `python3 -B -m services.checks.links` and `python3 -B -m services.checks.language` -- no issues.
- Parse the host configurations and check the forecast and update handoffs against the roles.

The 243 tests passed. The link check used the restored export and synthetic match data in a temporary database because the local store was absent. All 20 legacy reviews rendered with their previous anchors. The language check passed. Model settings matched the installed Codex catalog and Claude Code alias. Live forecasts and provider calls were outside this verification.
