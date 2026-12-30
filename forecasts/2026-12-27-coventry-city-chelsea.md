# Coventry City – Chelsea

Premier League, round 17, 27.12.2026 16:00 Kyiv time. Forecast updated 27.12.2026 15:19 using the [official Premier League lineups](https://www.premierleague.com/en/match/2645356/coventry-city-vs-chelsea/lineups).

## Forecast

- **Result: Chelsea to win.**
- **Score: 1:2.**
- **Total goals: 3, over 2.5.**
- Both teams to score: yes.
- Confidence: medium.

## Why

The model gives Chelsea the edge even before the starting elevens are picked. Over the last five matches [Coventry conceded 13 goals and allowed 2.25 xG per game](team:coventry-city/form#summary), while [Chelsea scored 10](team:chelsea/form#summary). Once the lineups were announced, the visitors' edge grew. Compared with the 12:36 forecast, Coventry's expected goals fell from 1.25 to 1.20, and Chelsea's rose from 1.94 to 2.09. The score and total goals stayed the same. The [formation pairing](../docs/tactics/formations.md#formation-matchups) helps the visitors a little.

A home goal is also likely. At home [Coventry have scored 13 times in 9 games](team:coventry-city/form#summary). Away from home [Chelsea have conceded 15 in 8 matches](team:chelsea/form#summary), and in the Premier League they allow 1.90 xG per game.

Further observations explain the forecast. The model makes no separate adjustments for them.

- On ratings, [Chelsea](team:chelsea/ratings#strength-by-position) are ahead of [Coventry](team:coventry-city/ratings#strength-by-position) in every unit of the starting lineup. The biggest gap is in goal (6.7 against 6.2) and in attack (7.0 against 6.5). [Martínez](team:chelsea/ratings#goalkeepers) and [Pinnock](team:coventry-city/ratings#defence) are playing below their usual level.
- [Coventry's long passes](team:coventry-city/tactics#style-of-play) let them get through the middle quickly. After losing the ball, space opens up for [Chelsea counter-attacks](team:chelsea/tactics#style-of-play). The difference between the [style pairings](../docs/tactics/styles.md#style-matchups) is within the standard error.
- [Lampard](team:coventry-city/coach#formations) more often plays 4-2-3-1, but today he has kept the 3-4-2-1 from the Bournemouth match. Against Chelsea he has [one win and two defeats](team:coventry-city/coach#against-premier-league-clubs). [Alonso](team:chelsea/coach#formations) usually plays 4-2-3-1 this season. The sample has none of his games against Lampard or Coventry. In the period since 2021/22 there are [no head-to-head matches between the clubs](team:coventry-city/head-to-head#summary).
- [Coventry score 5.4 out of 10](team:coventry-city/morale#team-assessment) after rescuing a point at Bournemouth. [Chelsea score 3.2](team:chelsea/morale#team-assessment) after a home defeat to Villa.
- [Coventry did not play in Europe](team:coventry-city/europe#results-by-season) in the seasons covered. [Chelsea won the Conference League, and last season went out to PSG in the round of 16 of the Champions League](team:chelsea/europe#knockout-rounds). Over the relevant seasons they average [2.09 points per match in Europe against 1.57 in the Premier League](team:chelsea/europe#europe-vs-premier-league), 2.33 at home and 1.81 away. Neither club is in European competitions this season. In three days they have Premier League matches against [Brentford](team:coventry-city/form#upcoming-matches) and [Ipswich](team:chelsea/form#upcoming-matches).

## Calculation

| Step | Expected goals | Why |
| --- | --- | --- |
| Team strength, home and away | 1.29 : 1.99 | goals and xG in Premier League matches since 2021/22, recent ones weigh more |
| Lineups | 1.21 : 2.08 | Coventry City: the official lineup creates 0.32 xG+xA less than usual. Chelsea: the official lineup creates 0.21 xG+xA more than usual |
| Formations | 1.20 : 2.09 | 3-4-2-1 against 4-2-3-1: matches with this pairing — 165, goal difference -0.03 for the home side |

## Lineups and absences

**Coventry City** **3-4-2-1** — Carl Rushworth / Aurèle Amenda, Bobby Thomas, Ethan Pinnock / Milan van Ewijk, Victor Torp, Gustavo Hamer, Stephen Mfuni / Yann Gboho, Tatsuhiro Sakamoto / Sidiki Cherif.

Lampard has changed the whole front three compared with the [Bournemouth match](team:coventry-city/lineups#all-lineups-this-season). Yirenkyi, Rudoni and Thomas-Asante are on the bench. Rudoni [had shoulder problems](https://www.premierleague.com/en/news/4803742), but [Fantasy](team:coventry-city/squad#player-form) already marks him as available. This season he has scored five goals and provided three assists. Awoniyi, Eccles, Woolfenden and Wright remain on the [list of absences](team:coventry-city/squad#unavailable-or-doubtful).

**Chelsea** **4-2-3-1** — Emiliano Martínez / Malo Gusto, Josh Acheampong, Maxence Lacroix, Pep Chavarría / Jordan Henderson, Moisés Caicedo / Cole Palmer, Morgan Rogers, Pedro Neto / João Pedro.

[Alonso on 26.12](https://www.chelseafc.com/en/news/article/alonso-updates-on-lacroix-and-emegha-fitness-ahead-of-coventry) confirmed Colwill's suspension, Emegha's injury and that Lacroix is ready. According to [Fantasy](team:chelsea/squad#unavailable-or-doubtful), Hato, James and Anselmino are also injured. [Palmer after illness and João Pedro after injury](https://www.premierleague.com/en/news/4803742) have returned to the starting lineup. Their [xG+xA per 90 minutes](team:chelsea/ratings#chance-creators) is 0.58 and 0.57 respectively.

## Lineup quality

The [rating](../docs/rules/lineups.md#lineup-quality) shows how close each team is to its own regular lineup. It is not added to expected goals separately.

- **Coventry City — 6.7 out of 10, almost the regular lineup.** Of the [key players](team:coventry-city/lineups#key-players), Rushworth, Thomas and Pinnock start. Rudoni is on the bench, [Awoniyi is injured](team:coventry-city/profile#absences). Dasilva and Grimes are also on the bench. Gboho and Sakamoto usually play out wide; today both are positioned more centrally, behind Cherif. [Cherif has 0.30 xG+xA per 90 minutes against Thomas-Asante's 0.42](team:coventry-city/ratings#chance-creators).
- **Chelsea — 9.0 out of 10, the regular lineup.** All [five key players](team:chelsea/lineups#key-players) start. Henderson and João Pedro start, Lavia and Welbeck are on the bench. In the formation Palmer is on the right and Neto on the left. Both know these positions, although Palmer more often plays centrally and Neto on the right. From the flank Palmer can attack the space behind Mfuni.
- The available news gives no direct explanation of why Lampard left Rudoni and Thomas-Asante on the bench, or why Alonso chose Henderson over Lavia.

## What could break the forecast

- [Chelsea's back four](team:chelsea/lineups#all-lineups-this-season) have started together only once, in the EFL Cup against Luton (2:0). Without Colwill the visitors may concede after a long pass, especially if Rudoni comes off the bench.
- [Coventry's back three](team:coventry-city/lineups#defensive-line) conceded 2.33 goals per game in three starts together. If the home side run short of chances without Rudoni and Thomas-Asante, the forecasts most at risk are the Coventry goal and the exact total goals.

## Probabilities for review

| Home side | Draw | Visitors | Over 2.5 | Both teams to score | Most frequent scores |
| --- | --- | --- | --- | --- | --- |
| 21% | 21% | 58% | 64% | 61% | 1:2 (10%), 1:1 (9%), 0:2 (8%) |

## Result

The match has not started yet.
