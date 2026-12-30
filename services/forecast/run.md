# Match forecast

The main agent runs it. Before starting, read the [forecast rule](../../docs/rules/forecast.md), the [match character rule](../../docs/rules/character.md) and the [betting rule](../../docs/rules/betting.md); read the others via the links in the steps. Which page to open for which question is in [links](../../docs/links.md). What is stored and what must be looked up for this match is in the [data rule](../../docs/rules/data.md#what-is-stored).

## 1. Update the data

Follow the [role and write order](AGENTS.md#roles). Stop on unavailable data. A missing or outdated morale review does not stop the forecast: it then says that morale was not assessed. Refresh both clubs together.

```sh
python3 -m services.teams --refresh <home> <away>
```

## 2. Read the teams

1. Check both coaches and profiles. Delegate a missing or changed coach to `coach-analyst`. Use the [team documentation](../../docs/rules/team-docs.md#a-new-team) for a new club.
2. **Delegate to `morale-analyst` once for each team at the start of every forecast.** News is not stored, so give each analyst the team, match and any new evidence. Wait for each fresh review and confirm the saved date, the stories, score and conclusion. A review from an earlier match cannot stand in for this call.
3. Delegate a profile to `team-analyst` only if it is missing or [due](../../docs/rules/team-docs.md#description-of-the-team): a new coach, a changed style, a transfer window or a new season. Form, absences and morale are not in it.
4. Run `python3 -m services.forecast <home> <away> --detail` for the draft. Record the fixture ID and time. Check the current reviews, form, tactics, chances, ratings, coaches, European commitments, lineups, absences and earlier meetings. Open specific team pages as needed.

## 3. Check lineups and absences

Give `lineup-analyst` the team names, match time and draft. Collect the [lineup findings](../../docs/rules/lineups.md), including expected starters, dated sources, confirmed absences, missing set-piece takers and contradictions.

Repeat the draft with `--fixture-id <id>` and the same [confirmed absence flags](../../docs/rules/forecast.md#lineup) that will be used for the tactical report and final forecast. If a lineup is published, delegate to `lineup-rater` with the match time, latest draft and absence findings. Collect the [quality assessment](../../docs/rules/lineups.md#lineup-quality) for published lineups only. Mark other lineups as expected and any pending formation as provisional.

## 4. Predict the match character

Give `match-analyst` the fixture ID, time, latest draft and exact `--without` flags. Include the following for **both teams**.

- Current profiles, coach findings, recent results, rest, tactics, ratings and relevant changes in player roles.
- Both fresh morale conclusions, relevant dated events and links.
- The lineup analyst’s findings, the actual selections from the draft, absences and replacements, and any published lineup assessments. Explicitly identify pending assessments.

Require the [tactical comparison](../../docs/rules/character.md#tactical-fit) and the [match analyst’s call](agents/match-analyst.md). Collect the lineup key, who attacks, who sits deep, active, mixed or passive, the tempo, comparison for each side, sources, counterargument and path to the note. Resolve discrepancies before accepting the call.

## 5. Check cards and corners

Once the lineups are checked, start `card-analyst` and `corner-analyst` at the same time. They can run alongside the match analyst. Give both the teams, the fixture ID and time, the lineup findings and, if there is one, the latest draft. Each writes only its own note:

- `data/notes/<fixture id>-cards.json`
- `data/notes/<fixture id>-corners.json`

The card analyst also gets players near a ban and the derby from the report, the corner analyst the corner takers. They follow the [cards and corners check](../../docs/rules/betting.md#cards-and-corners-check): no chance or price changes, a selection may be rejected with a concrete reason. Read every rejection. If the reason is a price or a feeling, return the note for correction. If the referee or a lineup changes later, ask the affected analyst again.

## 6. Read prices and record the forecast

1. Read the BetKing page as described in [the betting rule](../../docs/rules/betting.md#reading-the-line) and save the prices.
2. Recheck the news, absences, publication status, formations and the referee. If any relevant input changed, repeat the affected reviews and steps 3–5 before the final call. Run the final forecast with the lineup key, the same absence flags and all three notes. Prices must be younger than 60 minutes.

```sh
python3 -m services.forecast <home> <away> --fixture-id <id> --lineup-key <key> --character data/notes/<fixture id>.json --cards data/notes/<fixture id>-cards.json --corners data/notes/<fixture id>-corners.json --line data/quotes/<fixture id>.json
```

3. The final command refreshes both clubs and checks the key and the notes before saving. If it reports changed inputs, repeat steps 3–5 with the new selections and call. If it refuses a note, it names the field to fix. Recheck the price age before retrying.
4. The command names the bet. Explain it with the findings of both analysts: what they expect, how sure they are, what they rejected and why.
5. Write a file in `forecasts` following the [template](../../docs/templates/forecast.md) and a row in the [list of forecasts](../../forecasts/README.md).
6. Reply in chat [in the forecast format](../../docs/rules/forecast.md#user-response): winner, score, total goals, match character, best bet with its chance and grade, cards and corners, reasons, risks.
7. If the lineup is not out yet, give the time when the forecast should be updated and say that lineup quality has not been rated yet.

Every run is saved as `forecasts/runs/<id>.json` with the notes, prices, morale reviews, earlier meetings and ratings of the starters it used, and is never changed. This is the only place where they are kept. To show one again: `python3 -m services.forecast --replay <id>`.

## 7. After the match

`python3 -m services.forecast.review` compares all saved forecasts with results: winner, side of 2.5 goals, tempo and kind of game called and real, and the profit of one unit on each named bet. First delegate to [updater](agents/updater.md) with both teams and the finished fixture. Wait for its answer and stop on unavailable data.

On request, add the score and total goals to the “Result” section and to the [list of forecasts](../../forecasts/README.md). Write what came true and what did not. Do not rewrite the forecast itself.
