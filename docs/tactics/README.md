# Formations and styles

The descriptions are general football theory, written by the agent. The figures on which formation or style is stronger are calculated by the code from Premier League matches.

## Where to look

| Question | File |
|---|---|
| Which formation is stronger against which | [formations.md](formations.md#formation-matchups) |
| Which style is stronger against which | [styles.md](styles.md#style-matchups) |
| Who plays how in the Premier League | [styles.md](styles.md) |
| Formations and style of one team | `tactics.md` in the team folder, via the [list of teams](../teams/README.md) |
| How this affects the forecast | [Forecast rule](../rules/forecast.md#formations) |

## Formations

| Defenders | Formations |
|---|---|
| Four | [4-2-3-1](schemes/4-2-3-1.md), [4-3-3](schemes/4-3-3.md), [4-1-4-1](schemes/4-1-4-1.md), [4-4-2](schemes/4-4-2.md) |
| Three | [3-4-2-1](schemes/3-4-2-1.md), [3-4-3](schemes/3-4-3.md), [3-5-2](schemes/3-5-2.md) |
| Five | [5-4-1](schemes/5-4-1.md), [5-3-2](schemes/5-3-2.md) |

Rare formations have no descriptions. Their effect on the forecast is close to zero because there are too few matches.

## Styles

| Style | How the code recognises it |
|---|---|
| [Possession football](styles/possession.md) | Top six by possession |
| [High press](styles/high-press.md) | Top six by tackles in the opposition third |
| [Direct play](styles/direct-play.md) | Top six by share of long passes |
| [Low block](styles/low-block.md) | Top six by share of tackles near their own goal |
| [Counter-attack](styles/counter-attack.md) | Top six by number of fast breaks |
| [Set pieces](styles/set-pieces.md) | Top six by share of shots after set pieces |

To update the figures: `python3 -m services.tactics_docs`, once a month or after five rounds.
