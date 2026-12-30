# Team documentation

Team documentation is a set of pages for each team. Texts written by agents are files in [docs/teams](../teams/README.md), pages with numbers are built on request from saved responses of the sources. The team name is in Latin letters, as in `services/match_data/clubs.py`.

```sh
python3 -m services.teams
python3 -m services.teams arsenal
python3 -m services.teams arsenal form#summary tactics
```

The first command lists teams and pages, the second prints the profile, the third pages or single sections. Reading works offline, the second line of a page gives the date of its data. The first `--refresh` in a fresh clone [downloads every season](sources.md#data-for-the-code), about 45 minutes.

## Pages

| Page | Data | Contents |
|---|---|---|
| `profile` | agent's text | Description and conclusions following the [template](../templates/team/profile.md) |
| `ratings` | code from matches | [Rating](ratings.md) of every player: five seasons, current, score, strength of the units |
| `tactics` | code from matches | The team's and opponents' formations, playing profile, results against [styles](../tactics/styles.md) |
| `coach` | code from matches and the agent's coach text | [Coach](coach.md): career, formations over their career and now, results against every Premier League club |
| `events` | code from matches | Yellow and red cards, corners, goals for and against from corners, free kicks and penalties over two years, with coverage |
| `europe` | code from matches | European competitions over five seasons and the current one: how far they got, knockout ties, home and away, comparison with the Premier League, all matches |
| `head-to-head` | code from matches | Head to head with every club in the current Premier League over five seasons and the current one |
| `seasons` | code from matches | Five seasons and the current one: league position, points, goals, home and away, xG, other competitions |
| `form` | code from matches | Form in all competitions, every match of the season, upcoming matches |
| `squad` | code from matches | Absences, expected lineup, players' form |
| `lineups` | code from matches | [Regular lineup](lineups.md#lineup-quality) with each player's number of matches, key players, all the season's lineups, defensive line, central defence, holding midfield, attack: how often and with what result |
| `morale` | code from matches and the agent's morale text | [Morale](morale.md) of the team and players, recent and archived evidence |

Refresh the data before every forecast: `python3 -m services.teams --refresh <team>`.

## Saving a text

Agents write three texts: `profile` in Markdown, `coach` and `morale` in JSON following the [templates](../templates/README.md#team).

1. Write a draft to `data/drafts/<team>-<kind>.md` or `.json`.
2. Run `python3 -m services.teams --save <team> <kind> <draft>`. It checks the draft and writes the file in [docs/teams](../teams/README.md). If there are errors, it names them and leaves the stored file as it is: fix the draft and run it again. A morale text also adds its stories to `news.json`.

Only the latest version is stored. Older ones exist only in git history, so commit saved texts. A review older than the stored one is refused. Saving the coach also refreshes the team from the sources.

## References

Printed pages are not files, so team texts and forecasts point to them with a reference: `[text](team:arsenal/form#summary)` for a team page or its section. The read command accepts it as it is: `python3 -m services.teams team:arsenal/form#summary`.

Everything else is an ordinary link:

- In a draft of a team text write files from the project root, such as `docs/tactics/low-block.md` or `docs/rules/ratings.md#limits`. Saving a profile turns them into links that work from its folder, printing turns them back.
- In a forecast link files relative to it: `../docs/tactics/styles.md#style-matchups`.
- External sources are https links.

## Description of the team

- Answers the question "what to expect from this team" rather than retelling the tables.
- Every conclusion rests on a number from a team page or on a news story with a link.
- Do not duplicate tables, link to the section. There must be a "Where to look" table at the top.
- Name the team's strongest [style](../tactics/styles.md), the highest ratings and those playing below their level.
- The review date goes at the bottom. Review the description after a change of coach, a transfer window or five new matches.

## Identical structure

The pages, sections and columns of all teams are the same, the model is in the [templates](../templates/README.md#team). Check: `python3 -m services.teams.structure [team]`. If there is no data for a section, the section stays and says there is no data.

## A new team

1. Check that the team is in `services/match_data/clubs.py`. All 20 clubs of the 2026/27 season are already there.
2. Run `python3 -m services.teams --refresh <team>`. The pages leave out seasons outside the Premier League and name them in a separate line.
3. Add the club's official site to [sources](sources.md#news-sources) and its row to [links](../links.md#clubs). Check it: `python3 -m services.match_data.robots <url>`.
4. Pass the team to the [morale analyst](../../services/forecast/agents/morale-analyst.md) and the [coach analyst](../../services/forecast/agents/coach-analyst.md). Each finishes with `--save`.
5. Pass the team to the [team analyst](../../services/forecast/agents/team-analyst.md): it writes the description and finishes with `--save`.
6. Run `python3 -m services.teams.structure <team>` and `python3 -B -m services.checks.links`.
