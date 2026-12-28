# Architecture

Split on the model of time-in-status and personal-health: services separate from context, each module has its own `AGENTS.md`.

## Structure

```
football-forecast/
├── docs/
│   ├── rules/                # rules, one file per rule, with the list of sources
│   └── templates/            # forecast template
│       └── team/             # sections and columns of team pages, drafts of agent texts
├── services/
│   ├── database/             # local SQLite store, import, agent texts, news history and search
│   ├── match_data/           # source requests and database readers: matches, lineups, form
│   ├── model/                # goals, ratings, formations, styles, verdict, checks
│   ├── teams/                # team pages, saving of agent texts, structure check
│   ├── tactics/              # descriptions and comparisons of formations and styles
│   ├── forecast/             # forecast, procedure, roles
│   ├── checks/               # links and language of stored files
│   └── test_*.py             # tests
├── data/                     # not in git, except context.json
│   ├── football.db           # team data, tactics, forecast runs
│   ├── context.json          # tracked copy of texts, news, tactics and runs
│   ├── drafts/               # agent texts before saving
│   ├── quotes/, notes/       # prices and match characters
│   └── backups/
├── forecasts/                # forecasts, one file per match
├── .claude/agents/, .codex/agents/   # thin files pointing to the roles
├── _bmad/, .agents/skills/   # BMAD
├── README.md                 # project status
└── AGENTS.md, CLAUDE.md      # entry point
```

## Modules

| Module | Responsible for | Does not |
|---|---|---|
| [database](database/AGENTS.md) | The local store: facts for calculations, agent texts, tactics, news and forecasts | Does not calculate |
| [match_data](match_data/AGENTS.md) | The only access to the network and the cache, database readers, shared form and lineup calculations | Does not write the database |
| [model](model/AGENTS.md) | All calculations and checking their accuracy | Does not write texts, takes data only through `match_data` |
| [teams](teams/AGENTS.md) | Team pages, checking and saving agent texts, structure check | Does not write texts itself |
| [tactics](tactics/AGENTS.md) | Descriptions and comparisons of Premier League formations and styles | Does not write descriptions itself |
| [forecast](forecast/AGENTS.md) | Match forecast, agents' work procedure | Does not change team texts |
| [checks](checks/links.py) | Links and references, language of stored files | Does not change anything |

`teams`, `tactics` and `forecast` depend on `match_data`, `model` and `database`. `tactics` also reuses the section and link helpers of `teams`.

## Data flow

```
Premier League API ─────┐
Premier League Fantasy ─┼→ match_data → database → match_data readers → model ─┬→ team pages ─┐
Fantasy archive ────────┘  (cache .cache)   ↑                                  ├→ tactics ────┼→ agent → forecasts/<match>.md
                                            │                                  └→ forecast ───┤
Club news → agent drafts → --save ──────────┘                                                 │
Club news ────────────────────────────────────────────────────────────────────────────────────┘
```

Pages and comparisons are built on request, nothing generated is stored as a file. The forecast also adds the match character from the agent and prices from the BetKing page, then saves the run to the database.

Code calculates the numbers, the agent draws the conclusions. So a pre-match update does not wipe the analysis, and the agent does not rewrite statistics by hand.

## Cache

Match data stays forever only if saved at least two days after the game, season data if saved after 15 July. Until then, tables, injuries and played matches are refreshed hourly, lineups of a match within three hours of kickoff on every refresh. The `.cache` folder can be deleted, it will be rebuilt. It does not go into git.

The [database](database/AGENTS.md) is different: agent texts, news history, tactics and saved forecast runs cannot be downloaded again. Their tracked copy is `data/context.json`. Back up the whole database with `python3 -m services.database --backup`.

## Where to add new things

- A new source: a function in `services/match_data` and a row in [sources](../docs/rules/sources.md).
- A new stored fact: a table or column as described in [database](database/AGENTS.md#changing-the-schema), filled in `migrate.py`, read in `match_data`.
- A new team metric: in the relevant `services/teams` module.
- A new team page: a module in `services/teams` with `render`, a row in `PAGES` and a template in `docs/templates/team`.
- A new forecast factor: in `services/model` together with a check in `checks.py`. It goes into the calculation only if it reduces the standard error on past matches.
- A new bet market: a label in `services/match_data/betking.py` and a chance in `services/model/markets.py`, following the [betting rule](../docs/rules/betting.md).
- A new formation: save a description with `python3 -m services.tactics --save`, the pages will link to it. A new style also needs a trait in `services/model/styles.py`.
- A new team: follow the [rule](../docs/rules/team-docs.md#a-new-team), no code changes needed.
- An agent role: a file in `services/forecast/agents`, with thin [host configurations](forecast/AGENTS.md#roles) pointing to it.
