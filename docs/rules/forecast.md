# Forecast

## User response

A forecast is one specific result, not percentages. Format:

> **Manchester City to win 2:1.** The score on the board is 1:2, total goals 3, over 2.5. Both teams to score. Confidence medium.
> Character: cautious, the visitors sit deep and wait for counter-attacks. One or two sentences.
> Best bet on BetKing: Manchester City to win or draw at 1.40, chance 70%, a fair price without a clear advantage.
> Cards and corners: one sentence on what each analyst found, and which selection they rejected if there was one.
> Why: two or three reasons with links to the team pages.
> What could change the forecast: one or two things.

- Take the winner or draw, score and total goals from the "Forecast" section of the `python3 -m services.forecast` command. Do not change them yourself: they are consistent with each other.
- Take the bet, its chance and its grade from the "Best bet" section and keep the grade. It is the [most likely selection](betting.md#choice), not the best price. If the price is overpriced, say that skipping is better. The method is in the [betting rule](betting.md).
- Take the findings of the card and the corner analyst from the “Cards and corners” section. If a note is missing, say that this was not checked.
- Give percentages only if asked about them, except for the bet, where the match chance against the league norm explains the choice.
- Do not say "guaranteed" or "for certain". How often such forecasts have come true is in [accuracy](#accuracy).

## Calculation

Expected goals go through three steps, shown in the "Calculation" section, and then the match character. Only factors tested on [past matches](#accuracy) change the numbers. The agent's only lever is its call of the [match character](character.md), limited by measured effects. It adds no other adjustments.

### Team strength

Each team's attack and defence from Premier League matches since the 2021/22 season, adjusted for opponents. A match is weighted 70% on xG and 30% on goals, because xG shows strength better than a lucky shot. Recent matches carry more weight, the weight halves over 240 days. Home advantage is included both league-wide and for the individual team.

### Lineup

The xG+xA per 90 minutes of all eleven is compared with the team's last ten starting line-ups in the Premier League. If a chance creator who usually plays is missing, expected goals drop. Until the official lineup is out, the [expected one](lineups.md) is used.

If you know from club news that someone will not play and Fantasy does not yet show it, add the flag: `python3 -m services.forecast <home> <away> --without Haaland`. Only a confirmed absence, not rumours. It can be used several times.

### Formations

For each [pair of formations](../tactics/formations.md#formation-matchups) the goal difference beyond team strength is known. It is added to the forecast, shrunk towards zero if there are few matches. Identical formations have no effect.

### Match character

The agent predicts what kind of game it will be: tempo and who sits deep. A cautious match lowers expected goals, corners and shots, an open one raises them. The report shows expected goals before and after. The method and limits are in the [match character rule](character.md).

## What to analyse but not count

These sections explain the forecast but do not change the verdict. Say so in the forecast, so that a reason does not look like an adjustment.

### Styles

Describe how the teams' [styles](../tactics/styles.md) fit together, using their `tactics` pages. The differences between styles are smaller than the standard error, so they do not change the numbers directly. Use them as evidence for the [match character](character.md).

### Head to head

All matches over five seasons and the current one are on the team's `head-to-head` page. The link between past meetings and the next one beyond team strength is 0.04 with a standard error of 0.03, that is, there is almost none. Show the history, but do not change the forecast because of it.

### Coach

Take the "Coaches" section of the forecast command and the `coach` pages of both teams. Say which formation the coach usually plays, whether they have departed from it today, and what results they personally have against this club and this coach, giving the number of matches. If the coach has been at the club for less than half a season, the team's past seasons do not describe their football.

Tested on Premier League matches since 2024/25: the link between a coach's past results against a club and the next match beyond team strength is 0.05 ± 0.05, and that of the coach's overall contribution is −0.02 ± 0.05. So the coach profile does not change the numbers.

### European competitions

For each team go through the `europe` page: how far it has got over five seasons, how it plays in Europe compared with the Premier League, at home and away, against strong sides in the knockout stage. Tested on all Premier League clubs since 2022/23: the link between European results and the next league match beyond team strength is 0.03 ± 0.03, and that of a European tie four days before the game is 0.01 ± 0.06. So do not change a Premier League match forecast because of them.

What is really worth saying: whether the team has an important match in three or four days and whether the coach is changing the lineup. This can be seen in the "European competitions" section of the forecast command and in the [previous lineups](lineups.md).

### Lineup quality

Once the lineup is published, take the [rating](lineups.md#lineup-quality) of both teams and the finding of the [lineup rater](../../services/forecast/agents/lineup-rater.md). Say whose lineup is closer to the strongest, which key players are missing and who is out of position. A mixed or reserve lineup from the favourite is always a risk to the verdict.

Whether a lineup is the regular one, and the positions, have been tested on Premier League matches. The link with the result beyond team strength is weak, 0.07 ± 0.04, and on 430 matches from the 2025/26 and 2026/27 seasons the forecast did not become more accurate with them, −0.0011 ± 0.0044. Key players cannot be tested this way, because ratings as of the day of an old match have not been saved. So the rating does not change the numbers. The absence of chance creators is already counted [in the calculation](#lineup).

### Morale

Take the score and conclusion from the `morale` pages of both teams. This is a [judgement based on news](morale.md), it cannot be tested on past matches, so it does not change the numbers. Use the [fresh reviews](morale.md#when-to-update) for this forecast.

### Lineup units

Compare the defensive line for the match with the table on the `lineups` page: how many times it has started together and how much it has conceded. A defensive line that has not played together is a risk worth naming. Whether this makes the forecast more accurate has not been tested.

### Player ratings

Compare the units by [rating](ratings.md): where the advantage lies, who is below their level. Players' strength is already visible in the team's results, so the rating explains where it comes from.

### Form

Recent matches are already counted in team strength with a greater weight. Show [streaks](form.md) as explanation.

## Verdict

The code takes the most likely result, then the side of 2.5 goals, then the most likely score that fits both. Confidence: low is a favourite's chance of up to 45%, medium up to 60%, high over 60%.

## Forecast file

- One file per match in `forecasts`, named `YYYY-MM-DD-home-away.md`, following the [template](../templates/forecast.md).
- State what could break the forecast.
- After the match starts, do not change the forecast, only add the result.

## Accuracy

Tested on 28.12.2026 on past matches, each predicted only from the earlier ones. To recalculate: `python3 -m services.model.checks`.

| Season | Matches | Winner | Over or under 2.5 | Exact total goals | Exact score |
|---|---|---|---|---|---|
| 2023/24 | 380 | 58.4% | 56.8% | 17.4% | 7.6% |
| 2024/25 | 380 | 53.7% | 55.8% | 21.6% | 10.0% |
| 2025/26 | 380 | 48.9% | 57.9% | 25.5% | 10.8% |
| 2026/27 | 170 | 49.4% | 57.6% | 21.8% | 13.5% |

| Confidence | Matches | Winner called correctly |
|---|---|---|
| low | 439 | 42% |
| medium | 588 | 52% |
| high | 283 | 73% |

These tables are based on team strength only, without lineups and formations. The parameters were fitted on the 2023/24 and 2024/25 seasons, so the fairer rows are the last two. If you always pick a home win, you get 42.8% right on them.

What each factor adds, a lower logloss is better:

| Factor | Matches | Without it | With it | Improvement |
|---|---|---|---|---|
| xG in team strength, 2025/26 and 2026/27 | 550 | 1.0279 | 1.0261 | 0.0018 ± 0.0051 |
| Lineup, 2025/26 | 375 | 1.0243 | 1.0204 | 0.0040 ± 0.0022 |
| Formations, 2025/26 and 2026/27 | 550 | 1.0261 | 1.0227 | 0.0034 ± 0.0012 |
| Lineup quality, 2025/26 and 2026/27, not part of the calculation | 430 | 1.0275 | 1.0285 | −0.0011 ± 0.0044 |

Conclusions:

- Match character is not in these tables: past calls do not exist. Its effects were measured [separately](character.md#what-tempo-changes).
- The exact score comes true in about one match in nine. It is the best guess, not a promise.
- The verdict did not pick a draw once in 1310 matches, although every fourth match ends that way. It is almost never the most likely result, so when confidence is low mention it as a risk.
- The improvements are small. xG clearly helped on the fitting seasons, 0.9594 → 0.9500, while on newer ones the difference is within the standard error. The lineup weight on the fitting seasons is 0.20 ± 0.12.
- A team's home and away record adds very little, 0.9510 → 0.9500 on the fitting set. So its multiplier is strongly shrunk towards the average.
- The shrinkage for formations, 115 matches, was chosen before testing: according to it, the real difference between formations is rarely more than 0.15 goals.
