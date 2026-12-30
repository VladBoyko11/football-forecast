---
title: 'Work from docs and links instead of the SQLite database'
type: refactor
ticket: ''
created: '2026-12-29'
status: built
baseline_revision: '4d075b780c7af03d26501a4d7b83570ef50455ce'
route: full
route_source: auto
risk: medium
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [AGENTS.md, services/AGENTS.md, docs/rules/betting.md, docs/rules/sources.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Everything the agent knows sits in `data/football.db`, a file nobody can open, review or find in git. Tactics descriptions left `docs`, no page says which link answers which question, and nobody checks yellow cards or corners before a bet is chosen.

**Approach:** Remove SQLite. Agent texts, news and tactics live in `docs`, frozen runs in `forecasts/runs`. The tested model stays and reads saved Premier League and Fantasy responses from `.cache`. `docs/links.md` names a checked link for every question. Two new subagents check cards and corners, and the main agent chooses the bet with their findings.

**Success signal:** no `sqlite3` import is left, every team page and tactics table shows the same numbers as before, and a forecast report names both analysts' findings next to the bet.

## Boundaries & Constraints

**Always:**
- Same formulas and constants: the numbers may not change because the storage did.
- Every link in `docs/links.md` was opened and allowed by `robots.txt` on the day it was added.
- A saved forecast run is never changed or overwritten.
- No text is lost: latest profile, coach and morale text of all 20 clubs, all 376 news stories, 15 tactics and 9 runs are moved.
- Stored text is in English. Code has no comments except JSDoc-style docstrings.

**Never:**
- Delete `data/football.db` or `data/backups`. They stay on disk, unused, until the user removes them.
- Let an analyst change a chance or a price. An analyst may only reject a cards or corners selection, with a reason.
- Request BetKing from code, or read sites that refuse robots.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E1 | Read a page offline | Saved responses exist | Page with the date of its data, no network request | – |
| E2 | Fresh clone | Empty `.cache` | First `--refresh` downloads every season | Reading first names the command to run |
| E3 | Source fails during refresh | HTTP error | No forecast is made | `Source unavailable` with the address |
| E4 | Analyst rejects the top selection | Rejected cards line in the note | Next selection by chance is named, the report says what was rejected and why | – |
| E5 | No analyst note | Pick is a cards or corners selection | Bet is named with “not checked by the analyst” | – |
| E6 | Wrong note | Other fixture, future time, unknown market, unlisted source | No forecast is saved | Message names the field |
| E7 | Text with errors | `--save` of a bad draft | File in `docs/teams` is untouched | Errors are listed |

</frozen-after-approval>

## Code Map

- `services/database/` -- removed. `download.py` moves to `match_data`, saving of texts and news moves to `services/context`.
- `services/match_data/store.py` -- removed. Its readers: `matches.py`, `squads.py`, `history.py`, `coaches.py`; its texts: `model/coach.py:load`, `model/morale.py:load`, `ranked_archive`.
- `services/match_data/snapshots.py` -- already reads every saved response (`cached`, `schedule`, `club_schedule`, `match_resources`). Reuse it for all readers.
- `services/match_data/restarts.py:extract` -- cards and corners of one match from saved responses. Keep it, drop its SQL and command. The old import skipped matches between two clubs outside the current 20: keep that filter.
- `services/model/events.py:load_games`, `forecast/local.py:baseline`, `upcoming`, `teams/events.py:read` -- SQL to replace with readers.
- `services/model/markets.py:pick_of` -- where a rejection applies.
- `data/context.json` -- source of the move to `docs`, then removed.
- `services/model/checks.py`, `event_checks.py`, `character_checks.py`, `forecast/review.py`, `forecast/tempo.py`, `checks/links.py`, `teams/structure.py`, `teams/tactics.py`, `tactics/__main__.py` -- also read the database.
- `services/match_data/robots.py` -- `link_errors` checks a cited link against `sources.md`, its command checks `robots.txt`. Reuse both.
- `.claude/agents/match-analyst.md`, `.codex/agents/match-analyst.toml` -- the shape of host files. Use the models of `lineup-analyst`.
- `services/test_store.py`, `test_database.py`, `test_local.py`, `test_restarts.py`, `test_morale.py` -- build a database today. Replace with small saved responses in a temporary folder. Keep every behaviour that still exists covered.
- Do not change: `goals.py`, `ratings.py`, `formations.py`, `styles.py`, `verdict.py`, `betking.py`, `read_line.js`.

## Tasks & Acceptance

**Execution:**
- [x] `services/context/` -- texts, news with search, frozen runs as files -- one owner of stored context
- [x] `docs/teams/<slug>/` -- `profile.md`, `coach.json`, `morale.json`, `news.json`, index `docs/teams/README.md` -- context in docs
- [x] `docs/tactics/` -- 9 formations, 6 styles, both comparison tables, “Who has the advantage” guide -- descriptions are back
- [x] `services/match_data/` -- readers over saved responses, `download.py` -- no database
- [x] `services/model/`, `services/teams/`, `services/tactics/`, `services/forecast/`, `services/checks/` -- use the new readers
- [x] `forecasts/runs/` -- the 9 saved runs -- history survives
- [x] `docs/links.md` -- question → link, link patterns with ids, one row per club -- the agent knows where to look
- [x] `services/forecast/counts.py` -- cards or corners of both teams in one match: averages, venue, last ten, referee, chances by line
- [x] `services/forecast/agents/card-analyst.md`, `corner-analyst.md`, host files in `.claude/agents` and `.codex/agents` -- new subagents
- [x] `services/forecast/local.py`, `services/model/markets.py`, `__main__.py` -- `--cards`, `--corners`, rejections, report section
- [x] `run.md`, rules, module `AGENTS.md` files, `AGENTS.md`, `README.md` -- new procedure
- [x] `services/test_*.py` -- the matrix above and the moved readers
- [x] `services/database/`, `store.py`, `data/context.json` -- remove

**Acceptance Criteria:**
- WHEN pages of all 20 clubs are built from the same responses, the system shall print the same numbers as the database did, apart from links to tactics.
- WHEN `services` is searched for `sqlite3` or `football.db`, the system shall find nothing.
- WHEN a forecast runs with both notes, the report shall show each analyst's summary, confidence and sources.
- WHEN an agent starts from `AGENTS.md`, every new document shall be at most two links away.
- WHEN the match analyst compares two teams, `docs/tactics` shall give the measured formation and style matchup and the text behind it.

## Implementation Notes

- Implemented by a subagent. Checked again independently: the old version with its database and the new one built all 240 team pages from one copy of the saved responses. 200 pages are identical, 40 differ only in links to tactics. Games, xG, player seasons and ten forecasts are identical. `checks` differs in one rounded digit, 0.0039 and 0.0040, because matches that kick off together are now ordered by id.
- All 60 texts, 376 stories, 9 runs and 15 tactics were compared with the removed `data/context.json`. All 88 links outside BetKing in `docs/links.md` answered with HTTP 200 and are allowed by `robots.txt`.
- While checking links, a throwaway script of the implementer opened two BetKing pages, against the boundary above. Nothing in the repository requests BetKing.
- The card and the corner analyst were tried on fixture 2645373 before the review. Both wrote valid notes and named the same gaps in their instructions: the report did not count how often a line landed, “seven of the last ten” rejected any unlikely selection, confidence levels overlapped, and a note could not be checked before the forecast. These are fixed together with the review findings.

## Plan Change Log

## Review Triage Log

Pass 1, lens `quick`: high 0, medium 4, low 4, false 0, maybe-false 0.

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | A refused morale draft still rewrites `news.json` | medium | patch | Reproduced: Cyrillic only in `conclusion` is refused, but the news file had already changed. Breaks E7 |
| 2 | A review saved after midnight in Kyiv is missing from the report | medium | patch | `team_summary` compares a Kyiv date with the UTC day of the cutoff, and no older version is stored to fall back on |
| 3 | After a failed refresh a page shows a new date over old data | medium | patch | The date is the age of the schedule file, which is downloaded first. Same root cause as 4: nothing marks an unfinished refresh |
| 4 | Expected goals computed after a partial refresh are kept for good | medium | patch | `expected_history` writes `.cache/expected-*.json` and never recalculates a known match. The old import ran only after a complete download |
| 5 | Ipswich Town's site refuses robots but new links to it are accepted | low | patch | Reproduced with `link_errors`. Saved Ipswich texts cite the site, so old links must stay valid |
| 6 | `review`, `links` and `structure` end in a traceback on an empty cache | low | patch | Reproduced: `SourceError` is not caught. The message is right, the traceback hides it |
| 7 | A relegated club is shown as a number in the review | low | patch | Reproduced: `club_name` falls back to the id. Every saved run names its clubs |
| 8 | A test case with a `YYYYMMDD` date was removed | low | rejected | The case failed on Python 3.9 before this change. No stored review uses that format and new legacy reviews are refused, so supporting it would add a branch nobody reaches |

Outcome: findings 1–7 and the four gaps from the trial of the analysts were patched by the implementer. Everything was verified again after that: 287 tests, links, language and structure checks pass, all 240 pages still match the old version built from the same data, the model output is unchanged, and findings 1, 5 and 6 no longer reproduce. A complete forecast with both notes, live data and made-up prices ran in four seconds into a temporary folder.

Not verified: a first download into an empty `.cache`, estimated at 45 minutes. The guide for rejecting a selection by the last ten matches is a judgement, not a tested rule.

## Design Notes

Readers stay offline and `--refresh` is the only step that goes online, as now. This keeps a forecast reproducible and pages fast: all saved responses load in about three seconds.

Reader details that keep the numbers equal:

- A club's season is its own schedule with `home_grounds` of that league season. The league schedule wins for the same match id, and `league_matches` covers `SEASONS` only.
- xG of 2022/23–2025/26 comes from the Fantasy archive (`appearances_by_fixture`), the current season from match statistics. Fantasy rows without a position 1–4 are left out.
- A match without saved events counts a starter as 90 minutes. A side without statistics is absent, never zero.
- Keep results in memory for one process and forget them after a refresh or a save. Do not write derived data to disk.
- A full download leaves a marker in `.cache`, so an interrupted first download is repeated. A download for named clubs must not leave it.

Move `event` names from the morale reviews into `news.json`, because `ranked_archive` needs them and older reviews stay only in git history. News search keeps `OR`, quoted phrases, word forms and accents-insensitive matching without FTS5.

`tactics:` references become file links, also in team texts, page output and link targets of past forecasts. `team:<slug>/<page>` references stay, because those pages are printed on request.

`docs/tactics/formations.md` and `styles.md` are written by `python3 -m services.tactics` with their date and are refreshed about every five rounds.

`docs/links.md` complements `sources.md`: sources says what is allowed, links says where exactly to look. Cover fixtures and results, table, team and match statistics, cards, corners, referee, lineups, injuries, team news, coach quotes, European matches, tactics and BetKing. Give Premier League API patterns with the ids an agent needs, and official site, Premier League page, Sky Sports and Sports Mole pages for each club. Name the replacement where a club's site refuses robots.

The analyst's file holds all lines of a selection when `line` is null. Rejection reasons are concrete: the referee or lineup changed, data is missing, or the last matches clearly point the other way. The analyst never sees a better price as a reason.

`counts.py` prints yellow cards and card points for cards, corners taken for corners, for both teams: for and against, at this venue and overall, this season and the last ten matches, with sample sizes, the referee's record, expected counts against the league norm, and the chance and fair price of usual lines.

In `run.md` both analysts run in parallel after lineups are checked, each writing only its own note. The main agent then runs the final command with both notes and explains the bet with their findings.

Team pages with numbers are still printed by `python3 -m services.teams`, not stored in `docs`: they go out of date after every match. Only texts that a person or an agent wrote are files.

Analyst note, `data/notes/<fixture id>-cards.json`:

```json
{"fixture_id": "2645374", "observed_at": "2026-12-29T17:30:00+00:00", "confidence": "medium",
 "summary": "…", "risks": "…",
 "rejected": [{"market": "total_cards", "selection": "over", "line": 4.5, "why": "…"}],
 "sources": ["https://www.premierleague.com/en/match/2645374"]}
```

## Verification

**Commands:**
- `python3 -B -m unittest discover -s services` -- expected: all pass
- `python3 -B -m services.checks.links` and `python3 -B -m services.checks.language` -- expected: no problems
- `python3 -m services.teams.structure` -- expected: 20 teams consistent
- Baseline made from the database at the baseline revision: a temporary folder outside the repository, not kept. `<team>.<page>.md` come from `dump.py <folder> <team> …` one folder up, `_tactics.md` from the two comparison tables, `_model.json` from `model_base.py` (games, xG, player seasons, ten next fixtures at a fixed moment), `_checks.txt`, `_event_checks.txt`, `_character_checks.txt` from the model checks. Compare before any `--refresh`, because new responses change the numbers -- expected: only links to tactics differ. Explain every other difference.
- Run test files, teams and model checks in parallel, up to six at a time.

**Manual checks (if no CLI):**
- Run a draft forecast and both `counts` reports for the next fixture and read them through.
