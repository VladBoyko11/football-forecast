# model

All the project's calculations. It takes data from [match_data](../match_data/AGENTS.md), which reads stored facts and saved responses, and team texts from [context](../context/AGENTS.md). How the numbers affect the forecast is in the [forecast rule](../../docs/rules/forecast.md#calculation).

| File | What it does |
|---|---|
| `goals.py` | `fit` — team strength from goals and xG, `outcome` — probabilities, `score_grid` — all scores |
| `ratings.py` | `league_ratings` — [player ratings](../../docs/rules/ratings.md), `lineup_factor` — effect of the lineup |
| `formations.py` | `pair_effects` — formation against formation, `expected_history` — what the model expected from past matches |
| `styles.py` | `league_styles` — profile of each team, `trait_clashes` — style against style |
| `lineup_quality.py` | `main_lineup` — regular lineup, `key_players` — key players, `judge` — [quality of the published lineup](../../docs/rules/lineups.md#lineup-quality) |
| `coach.py` | [Coach](../../docs/rules/coach.md): check of the coach text, career matches, `--find` searches for a club in the source |
| `morale.py` | [Morale](../../docs/rules/morale.md): signals from the data, check of the morale text, summary |
| `events.py` | `expectations` — cards, corners, shots, penalties and set-piece goals of one match, `chance_over` — chance of a line |
| `character.py` | `foresee` — [match character](../../docs/rules/character.md) and what it changes |
| `activity.py` | `behaviour` — whether a finished match was [active, mixed or passive](../../docs/rules/character.md#active-or-passive) and who attacked, `activity_norms` — how often and with how many goals. Moves no number |
| `markets.py` | `price` — every [BetKing selection](../../docs/rules/betting.md) with its chance and expected return, `pick_of` — the most likely one that no [analyst](../../docs/rules/betting.md#cards-and-corners-check) rejected, `is_won` — settlement |
| `event_checks.py`, `character_checks.py` | Whether counts and tempo can be foreseen on past matches |
| `verdict.py` | `choose` — one result, score and total goals |
| `backtest.py` | Accuracy of team strength, parameter tuning, accuracy of the expected lineup |
| `checks.py` | Whether the forecast becomes more accurate with xG, lineup and formations, verdict accuracy, checks of rating, head to head, European competitions, lineup quality and coach |

- `python3 -m services.model.coach <team>` and `python3 -m services.model.morale <team>` show the signals to use before writing a text. For morale, `--draft <draft>` checks the stories and lists the players to assess. With `--check` they check the stored text; errors in a draft are reported by `teams --save`.
- If you change a parameter or add a factor, run `python3 -m services.model.checks` and update the [accuracy tables](../../docs/rules/forecast.md#accuracy).
- Tune parameters only on 2024/25, validate on newer seasons. The present ones were fitted on 2023/24 and 2024/25, before the project was reduced to two past seasons.
- The first 100 matches of the covered seasons are never predicted: nothing before them tells how strong the teams are (`WARM_UP` in `goals.py`).
