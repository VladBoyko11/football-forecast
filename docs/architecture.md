# Architecture

Split on the model of time-in-status and personal-health: services separate from context, each module has its own `AGENTS.md`.

## Structure

```
football-forecast/
├── docs/
│   ├── sources.md            # list of sources
│   ├── rules/                # rules, one file per rule
│   ├── templates/            # forecast template
│   │   └── team/             # team folder structure, file for file
│   ├── tactics/              # comparison of formations and styles, written by code
│   │   ├── schemes/          # formation descriptions, written by the agent
│   │   └── styles/           # style descriptions, written by the agent
│   └── teams/<team>/
│       ├── README.md         # description and conclusions, written by the agent
│       ├── form.md           # form in all competitions, from here on all written by code
│       ├── squad.md          # players and absences
│       ├── lineups.md        # regular lineup, key players, units, all the season's lineups
│       ├── morale.md         # morale, calculated from morale.json
│       ├── morale.json       # 10 news stories of the year and scores, written by the agent
│       ├── ratings.md        # rating of every player
│       ├── coach.md          # coach, calculated from data and coach.json
│       ├── coach.json        # coach's career and style, written by the agent
│       ├── tactics.md        # formations and playing profile
│       ├── events.md         # cards, corners and set pieces over two years, from the database
│       ├── europe.md         # European competitions
│       ├── head-to-head.md   # head to head
│       └── seasons.md        # five seasons and the current one
├── services/
│   ├── database/             # local SQLite store, import, news history and search
│   ├── match_data/           # source requests, matches, lineups, form
│   ├── model/                # goals, ratings, formations, styles, verdict, checks
│   ├── team_docs/            # team file generator
│   ├── tactics_docs/         # formation and style comparison generator
│   └── forecast/             # forecast, procedure, roles
├── data/                     # football.db, backups, prices and match characters, not in git
├── forecasts/                # forecasts, one file per match
├── .claude/agents/           # thin files pointing to the roles
├── _bmad/, .agents/skills/   # BMAD
└── AGENTS.md, CLAUDE.md      # entry point
```

## Modules

| Module | Responsible for | Does not |
|---|---|---|
| [database](../services/database/AGENTS.md) | The local store: facts for calculations, history of news, assessments and forecasts | Does not go online itself, does not calculate |
| [match_data](../services/match_data/AGENTS.md) | The only access to the network, cache, shared form and lineup calculations | Does not write documentation files |
| [model](../services/model/AGENTS.md) | All calculations and checking their accuracy | Does not write documents, takes data only through `match_data` |
| [team_docs](../services/team_docs/AGENTS.md) | Team data files, checking their structure | Does not touch the description written by the agent |
| [tactics_docs](../services/tactics_docs/AGENTS.md) | Comparison of Premier League formations and styles | Does not touch formation and style descriptions |
| [forecast](../services/forecast/AGENTS.md) | Match forecast, agents' work procedure | Does not change team documentation |

`team_docs`, `tactics_docs` and `forecast` depend on `match_data`, `model` and `database` and do not depend on each other.

## Data flow

```
Premier League API ─────┐                       ┌→ team_docs → docs/teams ────────┐
Premier League Fantasy ─┼→ match_data → model ──┼→ tactics_docs → docs/tactics ───┼→ agent → forecasts/<match>.md
Fantasy archive ────────┘  (cache .cache)       └→ forecast → winner, score ──────┤
Club news ────────────────────────────────────────────────────────────────────────┘
```

The forecast reads the database: `match_data → database → model → forecast`. It adds the match character from the agent and prices from the BetKing page, then saves the run back to the database.

Code calculates the numbers, the agent draws the conclusions. So a pre-match update does not wipe the analysis, and the agent does not rewrite statistics by hand.

## Cache

Match data stays forever only if saved at least two days after the game, season data if saved after 15 July. Until then, tables, injuries and played matches are refreshed hourly, lineups for an upcoming match every minute. The `.cache` folder can be deleted, it will be rebuilt. It does not go into git.

The [database](../services/database/AGENTS.md) is different: news history and saved forecasts exist only in `data/football.db`. Back it up with `python3 -m services.database --backup`.

## Where to add new things

- A new source: a function in `services/match_data` and a row in [sources](sources.md).
- A new team metric: in the relevant `services/team_docs` file.
- A new forecast factor: in `services/model` together with a check in `checks.py`. It goes into the calculation only if it reduces the standard error on past matches.
- A new bet market: a label in `services/match_data/betking.py` and a chance in `services/model/markets.py`, following the [betting rule](rules/betting.md).
- A new formation: a file in `docs/tactics/schemes`, the code will add the link to it itself.
- A new team: follow the [rule](rules/team-docs.md#a-new-team), no code changes needed.
- An agent role: a file in `services/forecast/agents`, with only a thin file in `.claude/agents` pointing to it.
