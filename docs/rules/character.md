# Match character

What kind of game to expect. Two attacking teams can still play a careful match, so the agent predicts the character of every game before the forecast is final.

## Two parts

| Part | Who | What it gives |
|---|---|---|
| Tempo by statistics | code | Chances of a cautious, balanced and open match from both teams' shots and touches in the box |
| The call | [match analyst](../../services/forecast/agents/match-analyst.md) | One tempo, confidence, the side that will sit deep, reasons with links |

Statistics foresee tempo weakly: the correlation of expected and real tempo is 0.21 ± 0.04 on 550 matches. That is why the call matters, and why it moves the numbers only within measured limits.

## Tactical fit

Use `python3 -m services.forecast.tempo <home> <away> --fixture-id <id>` with the same confirmed absences as the draft. For each side compare its home or away results with the whole Premier League season. Look at W-D-L, goals for and against and points per match by tempo, formation and their combination. Check opponent strength, possession and the actual games behind each row.

Compare the proposed starters with those matches by shared players and shared roles. Check which players have started in their proposed positions and who carries out the press, build-up or counterattack. A pending formation leaves roles unknown. A dash marks missing evidence and fewer than three matches is a small sample. State the limits and explain what the other side can do to disrupt that plan. Use this evidence for the call within the [measured limits](#how-the-call-is-used).

Then compare the formations and styles themselves: [who has the advantage](../tactics/README.md#who-has-the-advantage) gives the measured matchup and the text that explains it.

## What tempo changes

Matches of 2025/26 and 2026/27 split into thirds by real tempo, against what the model expected before kickoff:

| Real character | Goals | Corners | Shots | Shots on target | Cards |
|---|---|---|---|---|---|
| Cautious | ×0.86 | ×0.90 | ×0.81 | ×0.82 | ×1.01 |
| Balanced | ×0.99 | ×1.01 | ×1.01 | ×1.02 | ×1.03 |
| Open | ×1.08 | ×1.10 | ×1.22 | ×1.17 | ×0.99 |

## What a deep block changes

The quarter of matches where a team stayed deepest against its own norm. Depth is high recoveries, possession and entries into the final third.

| Count | The deep team | Its opponent |
|---|---|---|
| Goals | ×1.00 | ×0.96 |
| Corners | ×0.83 | ×1.21 |
| Shots | ×0.87 | ×1.14 |
| Shots on target | ×0.88 | ×1.08 |

One team defending deep moves corners and shots to the opponent. It does not lower the goal total by itself. Goals drop when both teams keep the tempo low.

## How the call is used

- Confidence sets the weight of the call: low 15%, medium 30%, high 45%. The rest stays with the statistics. These weights are a judgement, not a measurement.
- Without a call the numbers are exactly those of the tested model.
- A confident cautious call lowers expected goals by about 5–6%. It can turn a close total, but not a match the model sees as clearly high-scoring.
- `python3 -m services.forecast.review` compares each call with the real tempo. After 30 calls set the weights by how often they were right.

To repeat the measurements: `python3 -m services.model.character_checks`. The constants are in `services/model/character.py`.

## The file

`data/notes/<fixture id>.json`, not stored in git. The forecast run keeps its own copy.

```json
{
  "fixture_id": "2645374",
  "observed_at": "2026-12-29T17:30:00+00:00",
  "tempo": "cautious",
  "confidence": "medium",
  "deep_side": "away",
  "summary": "Who sets the tempo, who presses, who waits, and why.",
  "alternate": "What would change this picture, for example an early goal.",
  "sources": ["https://www.premierleague.com/en/news/…"]
}
```

Check the file before handing it over: `python3 -m services.forecast.notes character <fixture id>`. It works offline and prints that the note is valid or which field to fix.

`tempo` is `cautious`, `balanced` or `open`. `confidence` is `low`, `medium` or `high`. `deep_side` is `home`, `away` or `null`. With `null` the report still names a side that statistics show as deep, but no number moves because of it.
