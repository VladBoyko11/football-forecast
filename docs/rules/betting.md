# Best bet

For every match the service names the most likely selection from the BetKing line and says honestly how good its price is. It only analyses. Never place a bet, sign in, register or deposit for the user.

## Chance of a selection

Each selection gets four numbers, all visible in the report:

| Number | Meaning |
|---|---|
| This match | Chance from the model for these two teams, this referee and this [match character](character.md) |
| League norm | The same chance for an average Premier League match. The difference shows what is special about this game |
| Bookmaker | Chance implied by the price after removing the margin |
| Blended chance | The bookmaker's chance moved towards the model by the trust share below |

## Choice

The bet is the selection with the highest blended chance, not the one with the best price. Two conditions apply:

- Its price is between 1.30 and 5.00 and its chance at least 30%. Below 1.30 there are almost certain outcomes that pay next to nothing, such as a team scoring under 3.5 goals at 1.02.
- It wins at the forecast score, so the bet and the forecast do not contradict each other. If every priced selection contradicts the score, the most likely one is named and the report says so. Cards, corners and shots never contradict it.

Always tell the user the blended chance next to the price. The agent does not replace the pick with another selection because its price looks better.

## Price grade

Expected return = blended chance × price − 1. It grades the price of the pick and does not choose it.

| Grade | Expected return | Advice |
|---|---|---|
| value | 3% or more | Take it |
| fair price | from −3% to 3% | Only if the user wants to bet on this match |
| overpriced | below −3% | Better skip. The bet is likely to win, but the price is too low for its chance |

If the value appears only because of the analyst's match character, the report says so. Repeat that warning to the user.

BetKing's margin is about 5–6% on goals and about 10% on corners and cards, so most matches have no value, and the most likely selection is usually overpriced. Say so: a bet that often wins can still lose money in the long run.

## Where the model knows something

Counts are modelled like goals: how many the team makes, how many the opponent allows, home advantage, the league's recent level, and the referee for cards. Tested week by week on about 545 matches of 2025/26 and 2026/27, each from earlier matches only. Gain is the drop in logloss against the league rate.

| Count | Match total | Home team | Away team | Trust in the model |
|---|---|---|---|---|
| Card points | +0.0111 ± 0.0067 | +0.0100 ± 0.0053 | +0.0122 ± 0.0059 | 35% |
| Corners taken | +0.0072 ± 0.0055 | +0.0374 ± 0.0095 | +0.0210 ± 0.0083 | 20% on the total, 40% on a team |
| Shots | +0.0325 ± 0.0099 | +0.0770 ± 0.0128 | +0.0635 ± 0.0115 | 35% |
| Shots on target | +0.0188 ± 0.0056 | +0.0328 ± 0.0081 | +0.0355 ± 0.0071 | 25% |
| Set-piece goals | +0.0020 ± 0.0041 | +0.0011 ± 0.0030 | +0.0007 ± 0.0028 | BetKing has no such total |
| Penalties awarded | -0.0036 ± 0.0021 | +0.0004 ± 0.0022 | -0.0003 ± 0.0018 | 10% |
| Goals and result | see [accuracy](forecast.md#accuracy) | | | 25–30% |

- A gain above two errors is a real signal. Team corners and shots have it, cards almost.
- The match total of corners hardly differs from the league average.
- Set-piece goals and penalties of a team do not repeat from season to season. The model keeps them at the league average, however many a team scored before. The history is still on the team's `events` page.
- Trust shares are a judgement: past BetKing prices are not available, so they cannot be tested. [The review](../../services/forecast/run.md#6-after-the-match) collects results of named bets for that.

To repeat: `python3 -m services.model.event_checks`.

## BetKing settlement rules

Read on 28.12.2026 in the [betting rules](https://betkings.com.ua/rules-for-accepting-bids/). They decide what is counted:

- Everything is settled on 90 minutes with added time.
- Card markets: a yellow is one, a red is two, a second yellow makes three in total. The project calls this card points.
- Corners are corners taken, not awarded.
- Shots are shots on target, off target and blocked.
- Cards after the final whistle and to people off the pitch do not count, while the source may include them. The difference is rare.

## Reading the line

The site has no permitted interface for scripts, so code never requests it. The agent opens the match page in the built-in browser, as a person would, once per forecast:

1. Open `https://betkings.com.ua/sports-book`, then Premier League, then the match. Check both teams and the kickoff time.
2. Run [read_line.js](../../services/forecast/read_line.js) on that page. It opens tabs and headings and never clicks a price.
3. Save the returned JSON as `data/quotes/<fixture id>.json`.
4. Pass it to the forecast: `--line data/quotes/<fixture id>.json`.

Prices older than 60 minutes, another kickoff time or a started match are rejected. If the page cannot be read, give the forecast without a bet and show the table of differences from the norm with fair prices.
