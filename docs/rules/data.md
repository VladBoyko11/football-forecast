# Data

- Take numbers only from the team pages or the project's commands. The model's memory is out of date: players move, coaches change.
- Every number in a description or forecast must match the page or file you link to.
- Cite a news story with its date and a link to the source. The list is in [sources](sources.md).
- If sources contradict each other, record both versions. The club's official site carries more weight, then the more recent story.
- A page takes a finished match from the [stored facts](../seasons/README.md) and everything else from the last refresh.
- The season averages on the `seasons` page come from the source, while on the `tactics` and `form` pages the code calculates them from the matches. Possession and xG may differ by a few tenths, this is not an error.
- If there is no data, write "no data". Do not substitute a neighbouring season, an average or a guess.
- If a command ended with the words "Source unavailable", stop and say so. Repeat the refresh before reading pages. The second line of every page gives the date of its data. While a refresh has not finished, it also says so and names the command to repeat, because the date may then be newer than some of the numbers.

## What is stored

A fact belongs to one of three groups. The question is whether the next match or the next day can change it.

| Group | What | Where it is kept |
|---|---|---|
| Final, stored once | Finished matches: score, score at half-time, referee, line-ups and formations, coaches, minutes of goals, cards and substitutions, cards, corners, set-piece goals, chances, shots, saves. Completed seasons: table, club totals, player lines for past ratings | [docs/seasons](../seasons/README.md), written by the code after a refresh |
| Final, stored once | The coach's career, formations and style. Who the team is, its style, strengths, weaknesses and long-term picture | [docs/teams](../teams/README.md), written by agents |
| Looked up for every match | Injuries, suspensions, doubts and bookings, set-piece takers, joining dates, expected and official line-ups, table, schedule and rest, referee, news, morale, coach quotes, head to head, prices | Responses in `.cache`, working files in `data`. Never in `docs`. The forecast [freezes](../../services/context/AGENTS.md) what it used in its run |
| Calculated from the first two | Form, regular line-up, key players, ratings, averages, ranks, measured matchups | Printed on team pages, never copied into a text |

- A match is stored two days after kickoff, once the source has stopped correcting it. Until then pages read it from the last refresh.
- The code covers two completed seasons and the current one. Only the [head to head](forecast.md#head-to-head) looks further back.
- A text never states a count that the next match changes. It links to the page that prints it.
- Do not keep a news story, an absence or a quote for later. Look it up again: the old one may no longer be true.
