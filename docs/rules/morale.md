# Morale

Shows what mood the team and its key players are in, according to public news and match data. It is on the team's `morale` page.

The score is subjective. It cannot be tested on past matches, so [it does not change the forecast numbers](forecast.md#morale).

## Who does what

| Part | Who |
|---|---|
| Recent events, their impact, the criteria "News", "Health", "Coach and dressing room", "Pressure and goals", conclusion | [Morale analyst](../../services/forecast/agents/morale-analyst.md), saved as the [morale text](team-docs.md#saving-a-text) |
| The ranked archive, the criteria "Role", "Level of play", "Results", the total, the `morale` page | code |

## Scale

Each criterion is a whole number from −2 to +2:

| Score | Meaning |
|---|---|
| +2 | Clearly lifts: a new long contract, a trophy, a return after a serious injury |
| +1 | Rather good |
| 0 | Neutral or no news |
| −1 | Rather bad: rumours of leaving, criticism, less time on the pitch |
| −2 | Clearly weighs down: a public conflict, an open wish to leave, a serious injury |

Total = 5 + 2.5 × the weighted sum of the criteria, that is, from 0 to 10.

| Total | State |
|---|---|
| 7.5 and above | buoyant |
| 6.0–7.4 | good |
| 4.5–5.9 | steady |
| 3.0–4.4 | subdued |
| below 3.0 | low |

## Player criteria

Rated are the 11 players with the most minutes, the five with the highest [rating](ratings.md) and everyone who has played this season and has a news story in either selection. For someone who has left or has not yet played, write the word "team" in `about`.

| Criterion | Weight | How it is scored |
|---|---|---|
| Role | 30% | Code. Share of starts in the last 10 matches: at least 80% is +2, at least 60% is +1, at least 40% is 0, at least 20% is −1, less is −2. A further ±1 if it has changed by 30 points or more against the start of the season |
| Level of play | 25% | Code. The difference between this season and past ones in [rating](ratings.md): at least 0.8 is +2, at least 0.4 is +1, down to −0.4 is 0, down to −0.8 is −1, below is −2. Nothing to compare with is 0 |
| News | 30% | Agent. Contract, transfer, the coach's words, awards, criticism, relations with the club |
| Health | 15% | Agent. Only about readiness to play: injury-free and fresh +1, returned after a long lay-off +2, frequent minor injuries or fatigue −1, long-term injury −2 |

## Team criteria

| Criterion | Weight | How it is scored |
|---|---|---|
| Results | 25% | Code. Points per match in the last 10 against the three previous seasons, only those when the club was in the Premier League. If there were none, 0. Otherwise at least +0.4 is +2, at least +0.15 is +1, down to −0.15 is 0, down to −0.4 is −1, below is −2 |
| State of the players | 25% | Code. Average of the players' scores weighted by minutes |
| News of the year | 20% | Code. Average impact of both selections together, with each story’s weight halved every 90 days |
| Coach and dressing room | 15% | Agent. Trust in the coach, stability of the staff, public conflicts or unity |
| Pressure and goals | 15% | Agent. What the team is fighting for, the expectations of the club and supporters, affairs around the club |

## Choosing evidence

1. Research 20 distinct events from the review date through 90 days earlier. Cover at least three about individual players. Check each date and source, count different outlets and give one impact mark per event. Use the same `event` name for coverage of the same occurrence. If evidence is insufficient, report the gap.
2. Select by significance for the club and players, including both positive and negative developments. For equal impact prefer wider coverage. Check that the [approved source](sources.md#news-sources) confirms the event and that `python3 -m services.match_data.robots <url>` permits access.
3. Put these stories in `news` in the [draft](../templates/team/morale.json). Run `python3 -m services.model.morale <team> --select <draft>`. It fills `archive` from the club’s saved news 91–365 days before review. It ranks by absolute impact, then outlet count, then newest date. It takes at most ten eligible events and skips repeats across both selections. Keep the result even when it is empty.
4. The code compares links, normalized titles and event names where supplied. Check other reports of the same event yourself. For earlier stories, only names of current players with appearances this season remain in the draft. A story with no such player is attributed to `team`. The saved news keeps its original subjects.
5. After selection, assess the players listed by the command. Each judgement needs a source. A selected story supplies its own link. Give a `url` for any additional evidence and for both team criteria.
6. New saves require both lists and the archive selected from the saved news. Earlier ten-story reviews retain their original selection and scoring method under `morale#top-10-stories-of-the-year`. They are marked as legacy.

## What not to do

- Do not assess mental health and do not make diagnoses.
- Private life: only what the player or club has said publicly and what affects play. Do not name children or relatives.
- Do not present a rumour as fact: write "according to reports" and name the outlet.
- If there is no news about a player, give 0 and say so.

## When to update

Review each team afresh before every forecast and [after a match](../../services/forecast/agents/updater.md). Also review after a change of coach, a transfer window or a high-profile event. The page marks a review older than 30 days as stale. Between updates the code refreshes role, level and results itself.
