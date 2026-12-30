# Lineups and absences

## Before publication

1. Read the team's `lineups` page (`python3 -m services.teams <team> lineups`): all the season's lineups, formations, changes between matches, the most frequent defensive lines and central pairings.
2. The code builds the expected lineup. It takes the formation from the last Premier League match and puts one available player in each place. It looks at starts in the last six matches, where each older one counts half as much, at starts in this particular place recently and over the season, and at the usual position. When the team lacks its own player for a place, it takes one who plays next to it, and puts nobody in an unfamiliar place: it would rather write that it is empty. The rows go from goalkeeper to attack, within a row from right to left.
   - Anyone who started at least half of the last six matches but did not make the lineup is named separately. The code cannot tell one match on the bench through illness or rest apart from losing their place, so look for a news story about them.
   - Accuracy on 866 Premier League team lineups from the 2025/26 and 2026/27 seasons, when it is known who is missing from the squad: 9.23 players out of 11 and 8.35 in their own place. Selection by units alone gave 9.17 and 4.41. Substitutions were guessed correctly in 581 out of 939, so check every important one against the news.
   - To recalculate: `python3 -m services.model.backtest --lineups`, teams can be added. It covers only Premier League lineups. With cups and substitute appearances, as on the pages, 82 lineups of eight teams gave 8.96 and 8.24.
3. Check whether the coach is preparing for a more important match in two or three days.

## Absences

- Fantasy gives the list of injured, suspended and doubtful players. For each one who affects the forecast, find a second [source](sources.md#news-sources).
- The forecast command shows importance: share of the season's minutes, goals, starts in the last five matches, [rating](ratings.md).
- The code counts the absence of a chance creator itself based on the [lineup](forecast.md#lineup). If the club has confirmed an absence but Fantasy has not yet, pass the name with the `--without` flag. The code does not count the absence of a goalkeeper or defenders, so name it among the risks.
- Who takes penalties, corners and free kicks is on the `squad` page in the same order as the source gives it, with everyone who is out. If the first taker is missing, name the next one.
- With four yellow cards in the Premier League, the next one before round 19 means missing a match. The source itself names everyone who is one booking away and how long the ban would be. The `squad` page marks them, the cards report lists them for both teams.

## After publication

The lineup is published about 75 minutes before the game. Run `python3 -m services.forecast <home> <away>` again: the command will take the official lineup and formation itself, recalculate the result and show who has been starting recently but is not today, and vice versa. Whether this is the strongest lineup is told by [its quality](#lineup-quality). After that, update the forecast file.

The formation appears later than the lineup, and the source may correct the first version: on 26.12.2026 it changed Manchester City's formation from 4-3-3 to 4-2-3-1 within 20 minutes. So check the formation again about 45 minutes before the game, and until then call it provisional.

## Lineup quality

After publication, the [lineup rater](../../services/forecast/agents/lineup-rater.md) role says whether this is the team's strongest lineup. The command: `python3 -m services.model.lineup_quality <home> <away>`. For a played match add `--last`, then one team is enough.

| Part | Weight | Calculation |
|---|---|---|
| Regular starters | 50% | The average of two shares: starts of the named players against starts of the regular lineup, and how many regulars are among the eleven |
| Key players | 30% | Share of key players in the starting line-up, the more important ones weigh more |
| Positions | 20% | Average according to the table below |

| Position | When | What it gives |
|---|---|---|
| own | the player's most frequent role or at least half of their starts | 1 |
| familiar | at least three starts in it or at least a quarter of all | 0.85 |
| adjacent | next to the usual one: the neighbouring flank, a row higher or lower | 0.6 |
| unfamiliar | the rest | 0 |
| little data | fewer than three starts in three seasons | not counted |

| Score | Lineup |
|---|---|
| 8.0 and above | regular |
| 6.5–7.9 | almost regular |
| 5.0–6.4 | mixed |
| below 5.0 | reserve |

The weights and thresholds are an expert choice: by them, Newcastle's and Manchester City's Premier League matches this season come out as regular or almost regular, and EFL Cup matches with 8–10 changes as reserve.

**A key player** has two of four traits: starts at least 60% of matches, is in the team's top five by rating, in the top three by xG+xA, in the top three by minutes. Anyone who has played less than a quarter of the season's minutes is not considered key: the team has played without them, and their figures rest on a short stretch. When such a player returns from injury, mention it separately.

**The regular lineup** here means those who have started most often over the whole season, it is recorded on the team's `lineups` page. Do not confuse them with those who have been starting recently: they are covered by the "Recent starters" line in the forecast, meaning half of the last six Premier League matches.

- Only a published lineup is rated. An expected one is not.
- If the lineup came out without a formation, positions are not checked and the score is calculated from the rest.
- The role is taken from the source's formation. A player may be nominally placed in one spot and play in another.
- The rating compares a team with itself. A strong club's reserves may be better than a weaker club's regulars, the [ratings](ratings.md) are there for that.
- Do not record what was gathered before a match in the team texts. It goes into the [forecast analysis](forecast.md#lineup-quality).
