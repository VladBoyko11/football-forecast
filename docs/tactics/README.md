# Formations and styles

What each formation and style is, and which one does better against which. The descriptions are general football theory written by the agent. The numbers are calculated from Premier League matches.

## Who has the advantage

How to compare two teams before a match:

1. **Formations.** Take the formation each team is expected to start in from the forecast draft or its [squad page](../rules/team-docs.md#pages), `squad#expected-lineup`.
2. **Measured pair.** Find the pair in [formation matchups](formations.md#formation-matchups). “Above expectation” is what the first formation gained beyond team strength, “Forecast adjustment” is what the model adds. A pair that is missing has fewer than 15 matches, and equal formations cancel out.
3. **Styles.** Each team's strongest styles are in the first line of its `tactics` page and in the ranks of the [league table of styles](styles.md#premier-league-teams-202627), where the top six count. Find each pair in [style matchups](styles.md#style-matchups), the row plays against the column.
4. **The text behind it.** Open both descriptions below and read “Against whom”, “Strengths” and “Weaknesses”. Check who in the lineup has to do that job, for example the wing-backs of a 3-4-2-1.
5. **The teams themselves.** Compare with their own results: `tactics#against-opposing-formations` and `tactics#against-opposing-styles`.
6. **Weigh it.** A difference marked “no, may be random” is a hint for the [match character](../rules/character.md#tactical-fit), not an argument on its own. When theory and numbers disagree, say so and trust the numbers only if the difference is reliable.

The formation pair already [moves the forecast](../rules/forecast.md#formations). Styles [do not change the numbers](../rules/forecast.md#styles), so never count either of them twice.

## Formations

| Defenders | Formations |
|---|---|
| Four | [4-2-3-1](4-2-3-1.md), [4-3-3](4-3-3.md), [4-1-4-1](4-1-4-1.md), [4-4-2](4-4-2.md) |
| Three | [3-4-2-1](3-4-2-1.md), [3-4-3](3-4-3.md), [3-5-2](3-5-2.md) |
| Five | [5-4-1](5-4-1.md), [5-3-2](5-3-2.md) |

Rare formations have no description. There are too few matches with them to move the forecast.

## Styles

| Style | A team has it when |
|---|---|
| [Possession football](possession.md) | top six by possession |
| [High press](high-press.md) | top six by tackles in the opposition third |
| [Direct play](direct-play.md) | top six by share of long passes |
| [Low block](low-block.md) | top six by share of tackles near its own goal |
| [Counter-attack](counter-attack.md) | top six by number of fast breaks |
| [Set pieces](set-pieces.md) | top six by share of shots after set pieces |

## Keeping it current

`python3 -m services.tactics` writes [formations.md](formations.md) and [styles.md](styles.md) again, with the date in their first line. Run it about every five rounds, after a refresh of the data. Correct a description in its file.
