# Match character

What kind of game to expect: how fast it will be, who attacks, who defends and whether it will be active or passive. Two attacking teams can still play a careful match, so the agent predicts the character of every game before the forecast is final.

## Three parts

| Part | Who | What it gives |
|---|---|---|
| Tempo by statistics | code | Chances of a cautious, balanced and open match from both teams' shots and touches in the box |
| Behaviour in past matches | code | Who had the ball, who created chances and [what kind of game](#active-or-passive) every match of the season was |
| The call | [match analyst](../../services/forecast/agents/match-analyst.md) | Who attacks, who sits deep, active or passive, one tempo, confidence, reasons with links |

Statistics foresee tempo weakly: the correlation of expected and real tempo is 0.21 ± 0.04 on 553 matches. That is why the call matters, and why it moves the numbers only within measured limits.

## Active or passive

This part of the call describes how the teams play, not how many goals they score.

| Game | What it looks like | How the code measures a finished match |
|---|---|---|
| Active | Both teams attack and both create big chances | At least 2 big chances for each team and at least 5 together |
| Passive | One team keeps the ball but creates little, the other defends. For example, Arsenal against a team that waits in its own box | One team has at least 58% of the ball, and neither team has more than 2 big chances |
| Mixed | Anything else: one team dominates and creates, both are careful, or the picture changes during the game | The rest |

What each kind brought in 933 league matches since 2024/25:

| Game | Share | Goals per match | Over 2.5 |
|---|---|---|---|
| Active | 35% | 3.4 | 70% |
| Mixed | 48% | 2.7 | 52% |
| Passive | 17% | 2.0 | 31% |

- Passive does not always mean few goals: almost every third such match had three or more. One goal from a corner opens the game, and a strong side also scores from few chances. So judge the behaviour first and the score separately.
- Active or passive is not another name for the tempo. Of 93 passive games 45% were cautious, but 20% were open. Of 198 active ones 44% were open and 19% cautious.
- **The call does not change the numbers.** Earlier matches hardly tell the kinds apart: on 553 matches the quarter with the most expected big chances was active in 42% of cases against 31% in the lowest quarter, and passive games did not become rarer. The link is too weak to move a forecast. Only [tempo and a deep side](#how-the-call-is-used) do.
- The thresholds are a judgement, they are in `services/model/activity.py`. The team's `chances` page counts its games of each kind this season, and the report before a match shows them at the venue and against the upper and lower half of the table.

Who attacks and who defends:

- `both`: each team goes forward and accepts space behind it. An active game always has `both`.
- `home` or `away`: this team has the ball and the initiative. In a passive game the other one is the deep side.
- `null`: no team clearly attacks, for example two careful ones.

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

Measured again on 30.12.2026 on 553 matches with two past seasons in the model: every number here and in the next table came out within 0.01.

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
- Who attacks and active or passive explain the game and move nothing.
- `python3 -m services.forecast.review` compares each call with the real tempo and the real kind of game. After 30 calls set the weights by how often they were right.

To repeat the measurements: `python3 -m services.model.character_checks`. The constants are in `services/model/character.py`.

## The file

`data/notes/<fixture id>.json`, not stored in git. The forecast run keeps its own copy.

```json
{
  "fixture_id": "2645374",
  "observed_at": "2026-12-29T17:30:00+00:00",
  "tempo": "cautious",
  "confidence": "medium",
  "activity": "passive",
  "attacking_side": "home",
  "deep_side": "away",
  "summary": "Who attacks, who defends, who sets the tempo, and why.",
  "alternate": "What would change this picture, for example an early goal.",
  "sources": ["https://www.premierleague.com/en/news/…"]
}
```

Check the file before handing it over: `python3 -m services.forecast.notes character <fixture id>`. It works offline and prints that the note is valid or which field to fix.

`tempo` is `cautious`, `balanced` or `open`. `confidence` is `low`, `medium` or `high`. `deep_side` is `home`, `away` or `null`. With `null` the report still names a side that statistics show as deep, but no number moves because of it.

`activity` is `active`, `mixed` or `passive`. `attacking_side` is `home`, `away`, `both` or `null`. The check refuses a contradiction: an active game needs `both` and no deep side, a passive one needs one attacking team and the other one as `deep_side`, and a team cannot attack and sit deep at once.
