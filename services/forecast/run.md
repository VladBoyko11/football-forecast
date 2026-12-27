# Match forecast

The main agent runs it. Before starting, read the [forecast rule](../../docs/rules/forecast.md), the [match character rule](../../docs/rules/character.md) and the [betting rule](../../docs/rules/betting.md); read the others via the links in the steps.

## 1. Update the data

```sh
python3 -m services.teams --refresh <home> <away>
python3 -m services.forecast <home> <away>
```

The first command refreshes the [database](../database/AGENTS.md), from which the [team pages](../../docs/rules/team-docs.md#pages) are built. The second gives a short draft: result, expected counts, what differs from the norm, absences, coach, morale and news. Add `--detail` for the full comparison of form, ratings, styles, defensive line, European competitions and head to head. If a team has no profile, coach or morale text yet, first [add the team](../../docs/rules/team-docs.md#a-new-team). If a source is unavailable, stop and report it.

## 2. Read the teams

The draft is usually enough. Open a team page only for a specific question, using the “Where to look” table in its profile (`python3 -m services.teams <team>`). If a profile is more than five matches old, pass it to `team-analyst`, one agent per team. If the morale news is more than 30 days old, first pass the team to `morale-analyst`. If the coach is not described or has changed, use `coach-analyst`. Each finishes by saving its text. Then repeat both commands from step 1.

## 3. Check lineups and absences

Give `lineup-analyst` the team names, the match time and the “Teams” section from the draft. It returns confirmed absences, contradictions and links. The rule is [lineups and absences](../../docs/rules/lineups.md).

### The lineup is already published

Repeat the second command from step 1: it will pick up the official lineup. Give `lineup-rater` the team names, the match time and the `lineup-analyst` conclusion. It returns [lineup quality](../../docs/rules/lineups.md#lineup-quality): how close it is to the regular one, who is out of position, which key players are missing. This goes into the analysis and is not saved to team texts.

## 4. Predict the match character

Give `match-analyst` the draft and the conclusion from step 3. It decides whether the game will be cautious, balanced or open and who will sit deep, and writes `data/notes/<fixture id>.json`. Do not skip this step: two attacking teams can still play a careful match. If there are no subagents, do it yourself using [the role](agents/match-analyst.md).

## 5. Read prices and record the forecast

1. Read the BetKing page as described in [the betting rule](../../docs/rules/betting.md#reading-the-line) and save the prices.
2. Run the final forecast. Prices must be younger than 60 minutes:

```sh
python3 -m services.forecast <home> <away> --character data/notes/<fixture id>.json --line data/quotes/<fixture id>.json
```

3. If the club has confirmed an absence that Fantasy does not have, add [`--without`](../../docs/rules/forecast.md#lineup). Make no other adjustments.
4. Write a file in `forecasts` following the [template](../../docs/templates/forecast.md) and a row in the [list of forecasts](../../forecasts/README.md).
5. Reply in chat [in the forecast format](../../docs/rules/forecast.md#user-response): winner, score, total goals, match character, best bet with its grade, reasons, risks.
6. If the lineup is not out yet, give the time when the forecast should be updated and say that lineup quality has not been rated yet.

Every run is saved in the database and `data/context.json` and cannot be changed. To show one again: `python3 -m services.forecast --replay <id>`.

## 6. After the match

`python3 -m services.forecast.review` compares all saved forecasts with results: winner, side of 2.5 goals, tempo called and real, and the profit of one unit on each named bet. Refresh the teams first with `python3 -m services.teams --refresh <home> <away>`.

On request, add the score and total goals to the “Result” section and to the [list of forecasts](../../forecasts/README.md). Write what came true and what did not. Do not rewrite the forecast itself.
