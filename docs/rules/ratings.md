# Player ratings

Every player's rating is on the team's `ratings` page, calculated by code. The agent explains but does not change the numbers.

## Scale

| Score | What it means |
|---|---|
| 7.7 and above | Among the best in the Premier League in the position |
| 7.1–7.6 | Strong |
| 6.2–7.0 | Ordinary regular starter |
| below 6.2 | Weaker than average |

## Calculation

1. The basis is BPS, the Premier League Fantasy points system for all actions in a match: goals, assists, tackles, saves, errors. Taken per 90 minutes.
2. Each season is compared with the average of the same season for the same position. The average regular starter is 6.5.
3. "This season" and "Past seasons" are calculated the same way, so the difference between them shows whether the player is playing better or worse now. Less than 0.4 is "at their level".
4. The "Score" combines everything: this season's minutes weigh the most, each older season is 0.7 of the next one. With few minutes the score is closer to 6.5, reliability "low".

## What has been tested

To recalculate: `python3 -m services.model.checks`.

- Last season's rating really does predict the next one: the correlation from 2024/25 to 2025/26 is 0.36. Over the three pairs of seasons before that it was up to 0.61.
- The "Last 5" matches add almost nothing to the score: their weight for the next match is 0.03 against 0.88 for the score. Show them, but do not draw conclusions from them.
- The difference between seasons is useful for discussing a player, but this season is already counted in the score.

## Limits

- Only the last two completed seasons and the current one count. A player who missed both has dashes.
- Premier League only. A newcomer from another league has dashes and low reliability until they build up minutes.
- BPS rewards defenders and goalkeepers for clean sheets, so part of their score is the team's doing.
- BPS barely sees off-the-ball work.

The page shows the rating of today. Every forecast run keeps the ratings its starters had on that day, so that they can be checked against results later.

What goes into the forecast is not the score itself but the starters' xG+xA, because it is these that [improve accuracy](forecast.md#lineup).
