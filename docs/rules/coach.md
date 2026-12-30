# Coach

The current coach's profile is on the team's `coach` page. It shows which formations the coach has played over their career, what they play now and what results they personally have, whichever club they were working at.

## Who does what

| Part | Who |
|---|---|
| Career spells, formation according to publications, style, conclusion | [Coach analyst](../../services/forecast/agents/coach-analyst.md), saved as the [coach text](team-docs.md#saving-a-text) |
| The coach's matches, formations in the data, results against Premier League clubs, the `coach` page | code |

## What is in the data

- The match squad sheet names the coach, so matches before their arrival and after their departure are not included, while matches from different clubs are brought together. In the Premier League the coach is always named.
- There are the Premier League, English cups, Champions League, Europa League and Conference League. The Championship is there for only some years: 2021/22 is, 2023/24 is not. Matches from other leagues turn up in patches: for example, League One 2021/22, La Liga 2022/23 and 2024/25. So part of a career is visible only through publications. For a described coach the code takes all the years in the source, also those before the [covered seasons](data.md#what-is-stored): for Pochettino that is the Premier League since 2013. The column "Competitions in the data" shows exactly what has been counted: at Leicester, Maresca has only cup matches.
- While there is no description, the code finds the Premier League clubs of the covered seasons itself from the squad sheets. The source does not give the dates of arrival at and departure from previous clubs, so the first and last matches are shown.
- In some European matches the source does not give the formation. The result is then counted, the formation is not.
- If the coach is not named either, the match is counted by the exact dates of the spell in the coach text, so the departure date matters. The page states how many such matches there are.

## Career spells

- All senior teams the coach has managed, from the first to the current one, including reserve teams. Mention work as an assistant and youth teams under style if it explains something.
- `coach_id` is the coach's number in the source, shown by `python3 -m services.model.coach <team>`. From it the code sees that the coach has changed.
- Spells do not overlap, the last one is the current club with its `team_id`.
- `team_id` is the club's number in the source. To find it: `python3 -m services.model.coach --find <part of the name in English>`. If there is none, `null`.
- `formation` is the main formation according to a publication, not from memory. Several formations are separated by commas, the main one first. If the publication names no formation, "not stated".
- `summary` is how it ended: trophies, league position, reason for leaving. One sentence. For the current club say how the coach came and what has already been won or changed, without the present table position or record.
- `url` confirms the formation or the outcome of the spell.

## How to read it

- "Now" against "over their career" shows whether the coach brought their own formation or adapted to the players.
- "Above expected" is the goal difference per Premier League match beyond club strength according to the [model](forecast.md#team-strength). It is the fairest measure of the coach's contribution, because a strong club does not inflate it. If it is smaller than two standard errors, it may be chance. It is calculated only for the Premier League, so there can be fewer matches here than in the column next to it. The standard error takes into account the usual spread of a single match, because a few similar results do not yet mean precision.
- The record and "above expected" can diverge: losing to a stronger side does not mean playing worse than expected. In that case, give both.
- There are few matches against any one club, often two to four. State the number alongside.
- Whether these results help to predict the next match is covered in the [forecast rule](forecast.md#coach).

## When to update

Straight after a change of coach: the code will see a different coach and will not show the old description. Without a change, once a season. The code refreshes formations and results itself.

The text is stored, so the conclusion says what stays true: the usual formation, the style, how the coach reacts to an opponent. It [never states a count](data.md#what-is-stored) that the next match changes, such as this season's record or the number of matches with a formation. It links to the table that prints it. The page and the forecast state how many matches have passed since the "Described" date.
