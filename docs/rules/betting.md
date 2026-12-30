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

The bet is the selection with the highest blended chance, not the one with the best price. Three conditions apply:

- Its price is between 1.30 and 5.00 and its chance at least 30%. Below 1.30 there are almost certain outcomes that pay next to nothing, such as a team scoring under 3.5 goals at 1.02.
- It wins at the forecast score, so the bet and the forecast do not contradict each other. If every priced selection contradicts the score, the most likely one is named and the report says so. Cards, corners and shots never contradict it.
- The card or the corner analyst has not [rejected](#cards-and-corners-check) it. Then the next selection by chance is named, and the report says what was passed over and why.

Always tell the user the blended chance next to the price. The agent does not replace the pick with another selection because its price looks better.

## Cards and corners check

Before the bet is chosen, the [card analyst](../../services/forecast/agents/card-analyst.md) and the [corner analyst](../../services/forecast/agents/corner-analyst.md) check both teams. They start from the same report as the model:

```sh
python3 -m services.forecast.counts cards <home> <away> --fixture-id <id>
python3 -m services.forecast.counts corners <home> <away> --fixture-id <id>
```

The cards report also says who is [one booking away from a ban](lineups.md#absences) and whether the match is a derby. The corners report names the corner takers and whether they are available. This is context for the summary and the risks. It has not been shown to move the counts:

- Named rivalries since 2024/25 had 0.44 ± 0.38 card points more than expected, 44 matches. London derbies had 0.43 ± 0.33 fewer, 49 matches. All other matches had 0.05 ± 0.10 fewer, 530 matches. Nothing here is above two errors, so a derby is not a reason to reject.
- Whether a player close to a ban fouls less, or a missing corner taker lowers the number of corners, has not been measured. Name it, give no number.

An analyst never changes a chance or a price. The only lever is to reject a selection of their own markets, for a concrete reason:

- the referee or the lineup changed after the numbers were calculated;
- data is missing, so the chance rests on too little;
- the last matches [clearly point the other way](#when-the-last-matches-point-the-other-way), with the number of matches stated.

A better price elsewhere, a feeling or a disagreement with the bookmaker is not a reason. If nothing speaks against a selection, reject nothing: an empty list is a normal result.

### When the last matches point the other way

Compare the chance of a selection with how often it landed, both are in the table of chances by line. This guide is a judgement and has not been tested.

- Look only at selections with a chance of at least 30%, since the [choice](#choice) leaves out less likely ones.
- In the last ten overall matches of both teams the selection landed at least three matches fewer than its chance suggests. For a chance of 65% that is at most 3 of 10 for each team.
- In the last ten matches at this venue it is also below the chance for both teams.
- With fewer than ten matches with data for any of these numbers the guide does not apply.

An unlikely selection that rarely landed is no reason: a 40% chance fails in about six matches of ten anyway.

### The note

The note is `data/notes/<fixture id>-cards.json` or `data/notes/<fixture id>-corners.json`, not stored in git. The forecast run keeps its own copy.

```json
{
  "fixture_id": "2645374",
  "observed_at": "2026-12-29T17:30:00+00:00",
  "confidence": "medium",
  "summary": "What to expect from both teams and the referee, with numbers and sample sizes.",
  "risks": "What could turn it, for example a late change of the referee.",
  "rejected": [
    {"market": "total_cards", "selection": "over", "line": 4.5, "why": "One concrete reason."}
  ],
  "sources": ["https://www.premierleague.com/en/match/2645374"]
}
```

- `confidence` is `low`, `medium` or `high`.
- `summary`, `risks` and every `why` have at most 700 characters.
- `market` for cards: `total_cards`, `home_cards`, `away_cards`, `cards_1x2`. For corners: `total_corners`, `home_corners`, `away_corners`, `corners_1x2`.
- `selection` is `over` or `under`, for `cards_1x2` and `corners_1x2` it is `home`, `draw` or `away`.
- `line` is a half line, or `null` to reject every line of the selection. It is always `null` for `cards_1x2` and `corners_1x2`.

Check the note before handing it over: `python3 -m services.forecast.notes cards <fixture id>` or `corners`. It works offline and prints that the note is valid or which field to fix.

The forecast refuses a note for another match, from the future, with an unknown market or an outlet outside the [sources](sources.md), names the field and saves nothing. Without a note a cards or corners bet is still named, marked “not checked by the analyst”.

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

Counts are modelled like goals: how many the team makes, how many the opponent allows, home advantage, the league's recent level, and the referee for cards. Tested on 30.12.2026 week by week on about 550 matches of 2025/26 and 2026/27, each from earlier matches only. Set-piece goals are known for 300 of them. Gain is the drop in logloss against the league rate.

| Count | Match total | Home team | Away team | Trust in the model |
|---|---|---|---|---|
| Card points | +0.0086 ± 0.0071 | +0.0060 ± 0.0054 | +0.0113 ± 0.0062 | 35% |
| Corners taken | +0.0034 ± 0.0044 | +0.0325 ± 0.0087 | +0.0191 ± 0.0080 | 20% on the total, 40% on a team |
| Shots | +0.0225 ± 0.0090 | +0.0755 ± 0.0130 | +0.0637 ± 0.0117 | 35% |
| Shots on target | +0.0063 ± 0.0039 | +0.0296 ± 0.0072 | +0.0300 ± 0.0066 | 25% |
| Set-piece goals | +0.0009 ± 0.0036 | +0.0019 ± 0.0028 | +0.0018 ± 0.0027 | BetKing has no such total |
| Penalties awarded | −0.0020 ± 0.0025 | +0.0003 ± 0.0020 | +0.0017 ± 0.0026 | 10% |
| Goals and result | see [accuracy](forecast.md#accuracy) | | | 25–30% |

- A gain above two errors is a real signal. Team corners and shots have it, cards do not quite reach it.
- The match total of corners hardly differs from the league average.
- Set-piece goals and penalties of a team do not repeat from season to season. The model keeps them at the league average, however many a team scored before. The history is still on the team's `events` page.
- Trust shares are a judgement: past BetKing prices are not available, so they cannot be tested. [The review](../../services/forecast/run.md#7-after-the-match) collects results of named bets for that.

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
