---
title: Match behaviour call, stored facts of finished matches and dynamic pre-match data
source: user requests of 30.12.2026 in chat (agents, docs/teams, list of dynamic and stored data, decisions on it)
references:
  - services/forecast/agents/match-analyst.md
  - docs/rules/data.md
  - docs/rules/character.md
  - docs/templates/README.md
---

# Match behaviour call, stored facts of finished matches and dynamic pre-match data

## Intent & Invariants

The match analyst must say how the game will be played: who attacks, who defends, and whether it is active or passive. Everything that changes before a match is looked up for that match and never kept in `docs`. Everything that is final is kept in the project once. The roles `team-analyst` and `updater` stay and own the stored part.

- **INV-1** No news, morale, absence, expected line-up, form or head-to-head result is stored in `docs`.
- **INV-2** Only finished matches are stored, and only from responses downloaded two or more days after the kickoff.
- **INV-3** A page built from the stored facts equals the page built from the source responses.
- **INV-4** The active or passive call does not move the forecast numbers. It is judged separately from the score, because a passive game can bring many goals.
- **INV-5** A frozen run in `forecasts/runs` is never changed, and old runs stay readable.
- **INV-6** Every number comes from an allowed source. Data of the sources is not published: the repository is public, so files with stored facts stay out of git until the user decides otherwise.
- **INV-7** Everything stored is in English.

**Out of scope:** weather, running distance (the source has none for 2026/27), bets placed by an agent, changes of the goal model other than the number of seasons, pushing or a pull request.

**Must not change:** the verdict, the bet choice and the notes of the card and corner analysts, except the added evidence; saved forecasts in `forecasts/`.

## Requirements

### Stored facts

- **REQ-01** When a refresh succeeds, the system shall write every finished and settled match of the covered seasons to `docs/seasons/<season>.json`, one line per match: competition, stage, date, teams, score, half-time score, referee, formations, line-ups, coaches, minutes of goals, cards and substitutions, cards, corners and set-piece goals, and the statistics the pages use.
- **REQ-02** The stored statistics shall include big chances scored, missed and created, shots from the box, entries into the box, saves, and expected goals on target for and against.
- **REQ-03** When a season is complete, its file shall also hold the final table, season totals of the clubs and season lines of the players, from which past ratings are built.
- **REQ-04** When a match or a season is stored, readers shall use the stored facts, and a refresh shall not download them again. If a part is not stored, then readers shall use the saved responses.
- **REQ-05** If a response is missing or was downloaded before the match settled, then the system shall not store that part, and shall try again after the next refresh.
- **REQ-06** The system shall cover two completed seasons and the current one instead of five and the current one.

### Dynamic data

- **REQ-07** Head-to-head results shall be looked up from the source at each refresh of the club, over the current and five earlier seasons, and shall appear in the run, not in `docs`.
- **REQ-08** The news archive and its search shall be removed, with the stored `news.json` and `morale.json` of every club.
- **REQ-09** When the morale analyst finishes, the review shall be kept only as a local working file outside git, and the forecast shall freeze the review it used in the run. If the review is older than its limit, then the forecast shall not use it and shall say so.
- **REQ-10** The `squad` page shall show who takes penalties, corners and free kicks for every club, whose suspension is one booking away and when a player joined.
- **REQ-11** The report for the card analyst shall list players at risk of suspension on both teams and say whether the match is a derby. The report for the corner analyst shall name the corner takers and whether they are available.
- **REQ-12** The run shall freeze the ratings of the starters as they were on the day of the forecast.

### Match behaviour

- **REQ-13** The match analyst's note shall name who attacks (`home`, `away` or `both`), who sits deep, and the activity: `active`, `mixed` or `passive`.
- **REQ-14** If a note calls a game active but does not name both teams as attacking, or calls it passive but does not name one attacking team and the other one sitting deep, then the check shall refuse it and name the field.
- **REQ-15** The pre-match report for the match analyst shall show for each team's league matches this season possession, big chances, shots from the box and entries for both sides, the measured activity, and how often each kind happened overall and at the venue.
- **REQ-16** The forecast report shall say who attacks, who defends and whether the game is active or passive, with goals in past matches of that kind, and the run shall keep the call.
- **REQ-17** After the match the review shall show the called and the measured activity.
- **REQ-18** A new team page `chances` shall show big chances, box shots, entries, active and passive games, goals by period, results by half-time score, saves and shot quality.

### Roles and documents

- **REQ-19** `team-analyst` shall write only what stays true between matches: who the team is, style, strengths, weaknesses and the long-term picture. The profile template and all 20 profiles shall lose form, players, line-ups, morale and absences.
- **REQ-20** `updater` shall bring in the finished match and check that it was stored, and shall not refresh morale or absences.
- **REQ-21** `coach-analyst` shall leave current counts out of the conclusion, and stored conclusions shall not state counts that a match can change.
- **REQ-22** Rules, templates, role files, module guides, the README and agent descriptions shall describe the new behaviour, with one owner per fact.

## Verification

| Requirement | How |
|---|---|
| REQ-01 … 05, INV-2, INV-3 | Unit tests on a small cache; every page of all clubs built from stored facts and from responses, compared as text |
| REQ-06 | `services.model.checks`, `event_checks`, `character_checks` before and after, on the same test matches |
| REQ-07 … 12 | Unit tests, pages and reports of a real fixture |
| REQ-13 … 18 | Unit tests; shares and goals of each kind measured on saved league matches |
| REQ-19 … 22 | `services.teams.structure`, `services.checks.links`, `services.checks.language` |
| All | `python -B -m unittest discover -s services`, a full forecast of an upcoming match without saving it to the repository |
