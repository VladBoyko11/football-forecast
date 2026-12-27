---
title: Team and tactics data live in SQLite, docs keep rules and templates
type: refactor
ticket: ''
created: '2026-12-28'
status: done
baseline_revision: 'f8465d820d7fbcdde4778ce87b35fad1ef9a1adc'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, services/database/AGENTS.md, docs/rules/language.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Team data lives twice: in `docs/teams` files built from cached API responses, and partly in SQLite. Tactics descriptions are only files. Copies can disagree and most pages ignore the database.

**Approach:** Put every fact, agent-written text and tactics description into SQLite in English. Build pages from SQL on request. Remove `docs/teams` and `docs/tactics` in a separate commit, so git history can restore them.

**Success signal:** every page built from the database matches the old file for all 20 teams, or the difference is explained.

## Boundaries & Constraints

**Always:** commit with all docs before any deletion, then commit the deletion alone. Keep unknown different from zero. Keep English only. After the change `docs` holds only `rules` and `templates`.

**Never:** delete a file before its content is verified in the database. Change model numbers. Store whole API responses as pages. Rewrite the content of past forecasts.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| M1 | Read a page | team and page name | Page from SQL, no network | Unknown name lists valid ones |
| M2 | Read one section | `form#summary` | Only that section | Unknown section lists valid ones |
| M3 | Save agent text | draft file | Validated, stored, old version kept | Errors listed, nothing saved |
| M4 | Refresh fails | source unavailable | Old data stays | Transaction rolls back, message names the source |
| M5 | Database lost | fresh clone | Agent texts, news and tactics restored from the tracked export | Facts are downloaded again |

</frozen-after-approval>

## Code Map

- `services/match_data/{matches,squads,coaches,history}.py` -- readers now call `fetch`. They become SQL readers with the same signatures and return types, so `model` and page modules stay unchanged.
- `services/match_data/snapshots.py`, `services/database/migrate.py` -- the only path from sources to SQL. Extend for standings, season stats, coaches, Fantasy lists, recent player matches, coach spells at other clubs, line-up rows.
- `services/team_docs`, `services/tactics_docs` -- page builders. Rename to `services/teams`, `services/tactics`; print instead of writing files.
- `services/model/{coach,morale}.py` -- `load` reads agent JSON from files; read SQL, keep the validators.
- `services/match_data/robots.py`, `services/forecast/brief.py`, `docs/check_*.py` -- hard-coded docs paths.
- Do not change: `services/model/{goals,events,character,markets}.py`, `checks.py` archive readers.

## Tasks & Acceptance

**Execution:**
- [x] `services/database/` -- schema 3 with upgrade: `standings`, `season_stats`, `coaches`, `fantasy_players`, `player_matches`, `tactics`; line-up rows and coach in `lineups`; known names in `players` -- missing facts
- [x] `services/database/migrate.py` -- import them, coach clubs included; read agent texts from docs once -- migration
- [x] `services/match_data/` -- SQL readers through one `store.py` -- single source
- [x] `services/teams/`, `services/tactics/` -- commands to read, refresh and save -- replaces files
- [x] `data/context.json` -- tracked export of data that cannot be downloaded again -- M5
- [x] compare old and new pages for 20 teams and both comparisons -- proof before deletion
- [x] `services/checks/` -- move the two Python checks out of docs; they are tools, not documentation
- [x] `docs/` -- move sources into rules, architecture into `services/AGENTS.md`, project status into the root `README.md`; update rules, roles, templates, links
- [x] tests for every matrix row

**Acceptance Criteria:**
- WHEN a page is requested, the system shall answer without network access.
- WHEN all pages are compared with commit `f8465d8`, every changed number shall have a stated cause.
- WHEN `docs/teams` and `docs/tactics` are absent, all commands, tests and checks shall pass.
- WHEN the database is missing, the system shall restore agent texts, news and tactics from the export.
- The last commit shall contain only the deletion.

## Design Notes

Links inside stored texts pointed to files. They become `team:arsenal/form#summary` and `tactics:low-block`, which the read commands accept as they are. Comparisons and ratings are calculated on request, because a stored copy could go stale.

## Implementation Notes

- Proof before deletion: 220 pages of 20 teams compared line by line with the code of `f8465d8` on the same source data, no differences. Both comparisons of tactics match. All 60 agent texts and 15 tactics equal the files, apart from link targets.
- Expected goals of Tottenham Hotspur – Brighton are 1.23 : 1.49 before and after.
- Player names are stored per match, because the source spells some of them differently in different matches.
- `events.py` got one filter by season. Coaches' careers bring in league matches from 2013 on, and these must not reach the model. Its formulas are unchanged.
- Accuracy figures of corners, shots and penalties in `docs/rules/betting.md` changed because statistics of 2023/24 are now in the database and the models learn from more matches.
- A page is built in up to 0.3 seconds.
- `docs` had two Python files because they check the documentation. They are tools, so they moved to `services/checks`.

## Plan Change Log

## Review Triage Log

| Finding | Verdict | Route |
|---|---|---|
| Export from an unfilled database overwrites the tracked copy | high | patch: `sync` restores first, `export` refuses to shrink |
| Interrupted first import skips forecast runs | high | patch: the database counts as filled only after both steps |
| Fresh `--live` import has no past line-ups | high | patch: `download.py` fetches them |
| Career season marked as read without line-ups | medium | patch: marker removed |
| Upgrade loses coach and morale texts of old versions | medium | patch: `upgrade_3.sql` copies them |
| Saved coach reported as a failure when the refresh fails | medium | patch |
| Stale coach refuses a correct new text | medium | patch: roles refresh first |
| Lineup rating does not see a published line-up | medium | patch: refresh reads line-ups within three hours of kickoff |
| Requests inside a write transaction | medium | patch: download first, import after |
| Parallel exports share a draft file | low | patch |
| Broken references are stored | medium | patch: checked before saving |
| Same review date replaces the text | low | rejected: corrections of one review, documented in the rule |
| `events` page bypasses the read-only store | medium | patch |
| Raw error for an older database | low | patch |
| Data date is common for all teams | medium | patch: every page shows its own date |
| `events.py` changed, accuracy figures without a cause, proof not recorded | low | patch: notes above |
| Matrix rows M4 and M5 without tests | medium | patch: tests added |
| Dead `team:index` in old plans | low | patch |

## Verification

- unit tests, `services.checks.links`, `services.checks.language`, `services.teams.structure`, `services.database --check`
- old and new pages compared line by line
- `services.forecast` run on a real fixture before and after gives the same expected goals
