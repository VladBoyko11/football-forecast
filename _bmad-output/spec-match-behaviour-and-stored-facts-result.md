---
title: Match behaviour call, stored facts of finished matches and dynamic pre-match data
ticket: ""
source: "_bmad-output/spec-match-behaviour-and-stored-facts.md"
status: built
interactive: true
review: "medium"
baseline_revision: fd3203b411932ddfbc6dbb1e7369d7ed2f015db8
---

# Result

The match analyst now names who attacks, who defends and whether the game is active or passive. Final facts are stored once, everything that changes before a match is looked up. All checks below ran offline on 30.12.2026, on the responses already saved in `.cache`, as the user asked.

## Verification & AC Proof

Tests run with `python -X utf8 -B -m unittest`, 312 tests in `services`, all pass. "Page comparison" builds every page of all 20 clubs twice, from the stored facts and from the saved responses, and compares the text: 0 of 240 differ.

| ID | Implementation | Executed test or command | Observed result |
|---|---|---|---|
| REQ-01 | `services/match_data/facts.py:66`, `:124` | `services.test_facts` (`test_readers_see_the_same_from_the_file_as_from_the_responses`), `python -m services.match_data.facts arsenal ipswich-town` | Pass. 2024/25 380 of 380 league matches, 2025/26 380 of 380, 2026/27 170 of 173, the other 3 are under two days old |
| REQ-02 | `services/match_data/stored.py:11` | `test_every_statistic_the_models_read_is_stored`, page comparison | Pass, 0 of 240 pages differ |
| REQ-03 | `services/match_data/facts.py:85` | `test_completed_season_keeps_the_table_totals_and_players`, `test_table_without_a_club_is_looked_up_again_and_kept_until_then` | Pass on test data. The real table and club totals from the source: NOT VERIFIED, see the gaps |
| REQ-04 | `services/match_data/stored.py:38`, `services/match_data/facts.py:138`, `services/match_data/restarts.py:198` | `test_stored_match_is_not_downloaded_again`, `test_cards_and_corners_survive_without_the_commentary_and_the_cache` | Pass. 912 stored matches give the same cards and corners with and without `.cache` |
| REQ-05 | `services/match_data/facts.py:63`, `services/match_data/matches.py:138` | `test_response_downloaded_too_early_is_not_stored_and_is_taken_later`, `test_missing_commentary_leaves_the_counts_out` | Pass |
| REQ-06 | `services/match_data/matches.py:18`, `services/model/goals.py:9` | `services.model.checks`, `event_checks`, `character_checks`, `backtest` | Logloss with two past seasons instead of five: 1.0261 → 1.0272 for 2025/26, 1.0303 → 1.0318 for 2026/27 |
| REQ-07 | `services/match_data/meetings.py:4`, `services/forecast/brief.py:177`, `services/forecast/local.py:97` | `services.test_forecast` (`test_teams_that_never_met`), offline forecast Arsenal – Ipswich Town | Pass. 3-0-0, goals 9:2, kept in the run, absent from `docs` |
| REQ-08 | `services/context/news.py` and 40 JSON files removed | `git ls-files docs/teams` for `news.json`, `morale.json`; `services.checks.links` | None left, links valid |
| REQ-09 | `services/model/morale.py:27`, `:277`, `services/forecast/local.py:120` | `test_morale_review_is_a_local_file_outside_the_docs`, `test_run_freezes_the_whole_review_and_an_old_one_is_not_used` | Pass. A review older than 7 days is not used |
| REQ-10 | `services/teams/squad.py:36`, `:42`, `services/match_data/squads.py:241` | `test_squad_page_shows_takers_risk_and_the_day_of_joining`, squad pages of 20 clubs | Pass |
| REQ-11 | `services/forecast/counts.py:144`, `:155`, `:165` | `test_card_report_names_players_near_a_ban_and_the_derby`, `test_corner_report_names_the_takers_in_order` | Pass |
| REQ-12 | `services/forecast/local.py:90` | `test_forecast_with_both_notes_freezes_their_findings`, offline forecast | Pass, the run holds the ratings of all starters |
| REQ-13 | `services/forecast/notes.py:20`, `:87` | `test_complete_note_is_accepted` | Pass. `null` is accepted too, see the rulings |
| REQ-14 | `services/forecast/notes.py:87` | `test_call_that_contradicts_itself_names_the_field` | Pass |
| REQ-15 | `services/forecast/tempo.py:113`, `:137` | `test_results_are_team_relative_and_lineups_join_by_match_id`, `python -m services.forecast.tempo` offline | Pass |
| REQ-16 | `services/forecast/local.py:136`, `:157` | `test_every_kind_of_game_says_who_attacks`, offline forecast | Pass. "Arsenal keep the ball and attack, but should create few big chances. Ipswich Town defend." |
| REQ-17 | `services/forecast/review.py:21`, `:26` | `test_review_settles_the_last_run_only`, `services.forecast.review` | Pass. Old runs show "—" as the call and the measured kind |
| REQ-18 | `services/teams/chances.py:155` | `services.test_activity`, page comparison | Pass |
| REQ-19 | `docs/teams/*/profile.md`, `docs/templates/team/profile.md`, `services/forecast/agents/team-analyst.md` | `services.teams.structure`, search for form links and ranks in the profiles | Consistent structure, 20 teams. No link to `form` except one that names a coach change |
| REQ-20 | `services/forecast/agents/updater.md` | Read against the rule, links check | Pass. A run of the role: NOT VERIFIED |
| REQ-21 | `docs/teams/*/coach.json`, `services/forecast/agents/coach-analyst.md` | Search for present counts and places in the texts, structure check | Pass. Dated facts with a source are kept |
| REQ-22 | `docs/rules`, `docs/templates`, `services/*/AGENTS.md`, `README.md`, `.claude/agents`, `.codex/agents` | `services.checks.links`, `services.checks.language`, `services.teams.structure` | 108 files with valid links, at most 2 links from `AGENTS.md`; all in English |
| INV-1 | `docs/rules/data.md`, `docs/teams` | Files in `docs/teams`: only `profile.md` and `coach.json` | Holds |
| INV-2 | `services/match_data/matches.py:138` | `test_match_is_stored_only_two_days_after_the_kickoff` | Holds |
| INV-3 | `services/match_data/stored.py:38` | Page comparison | 0 of 240 differ. Tables and club totals are outside this comparison |
| INV-4 | `services/forecast/local.py:136` | `test_call_of_the_kind_of_game_does_not_move_the_numbers` | Goals, cards, corners and shots are the same for both calls |
| INV-5 | `forecasts/runs` unchanged | `python -m services.forecast --replay` for every run, `git status forecasts` | 11 of 11 replay, no file changed |
| INV-6 | `.gitignore:14` | `git check-ignore docs/seasons/*.json` | All three season files are ignored |
| INV-7 | — | `services.checks.language` | "All stored context is in English" |

## Rulings

- `attacking_side` may also be `null`, only in a mixed game. REQ-13 lists three values, but without `null` the analyst would have to name an attacker in a game where nobody clearly attacks.
- Team data came from git history and the saved responses, no network refresh. The user asked for this.
- Season files stay out of git, because the repository is public and [the data rule](../docs/rules/data.md) forbids publishing copies.
- Aston Villa – Coventry City was added to the list of rivalries.

## Review

Executed level: medium. Three independent reviewers read the diff in parallel: stored facts and model, forecast and reports, documents and team texts. Verdict: no high-severity findings, all confirmed findings are fixed.

Fixed after the review:

- Deleting `.cache` lost cards and corners of 168 matches of 2024/25. They are now read from the stored statistics and events.
- A new statistic in `STATS` or a lost season file could overwrite a season with empty parts. The next refresh is now a complete one.
- A league table without all clubs, or totals without all numbers, is looked up again.
- A morale draft without `news` crashed instead of naming the field.
- The rule allowed `attacking_side: null`, the check refused it.
- The head-to-head line hid that the source has no 2023/24 Championship.
- The suspension table showed the Fantasy count of bookings, not the count of the league.
- Possession was rounded so that 57.5% looked like the 58% limit.
- Profiles and four coach summaries still held present form and places, and four claims were not supported by the linked page.
- Smaller wording: shot quality, derby, passive game and numbers, joining date, leftovers of the news archive.

Rejected findings:

- "Set-piece goals are known for 74 matches, not 300": `services.model.event_checks` prints 300.
- "`store()` drops a match that leaves the schedules": readers start from the same schedules, and the match returns with them.

Coverage gaps:

- A refresh and a forecast over the network with the new code: NOT VERIFIED. The season tables on this machine were rebuilt from old pages in git and lack the clubs that were relegated. The next refresh replaces them.
- A real run with all three analyst notes and prices: NOT VERIFIED.
- Python 3.9 at run time: NOT VERIFIED, only a scan of the syntax. The tests ran on 3.13.
- Suspension flags after round 19: NOT VERIFIED.
- The derby and active or passive measurements in the rules came from one-off scripts, no project command repeats them.
