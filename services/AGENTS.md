# Architecture

Split on the model of time-in-status and personal-health: services separate from context, each module has its own `AGENTS.md`.

## Structure

```
football-forecast/
├── docs/
│   ├── links.md              # which page answers which question
│   ├── rules/                # rules, one file per rule, with the list of sources
│   ├── tactics/              # formations, styles, comparisons, who has the advantage
│   ├── teams/<team>/         # profile.md, coach.json
│   ├── seasons/              # facts of finished matches and seasons, one file per season, not in git
│   └── templates/            # forecast template
│       └── team/             # sections and columns of team pages, drafts of agent texts
├── services/
│   ├── context/              # stored texts, frozen forecast runs
│   ├── match_data/           # requests, stored facts, saved responses and their readers: matches, lineups, form
│   ├── model/                # goals, ratings, formations, styles, verdict, checks
│   ├── teams/                # team pages, saving of agent texts, structure check
│   ├── tactics/              # comparisons of formations and styles
│   ├── forecast/             # forecast, cards and corners report, procedure, roles
│   ├── checks/               # links and language of stored files
│   └── test_*.py             # tests
├── forecasts/                # forecasts, one file per match
│   └── runs/                 # frozen runs with everything they were based on
├── data/                     # not in git
│   ├── drafts/               # agent texts before saving
│   ├── morale/               # the last morale review of each team, used while it is fresh
│   └── quotes/, notes/       # prices, match characters, card and corner notes
├── .cache/                   # saved source responses, not in git
├── .claude/agents/, .codex/agents/   # thin files pointing to the roles
├── _bmad/, .agents/skills/   # BMAD
├── README.md                 # project status
└── AGENTS.md, CLAUDE.md      # entry point
```

## Modules

| Module | Responsible for | Does not |
|---|---|---|
| [context](context/AGENTS.md) | The only owner of stored context: team texts and forecast runs as files | Does not calculate or check the meaning of a text |
| [match_data](match_data/AGENTS.md) | The only access to the network and the cache, stored facts, readers of both, shared form and lineup calculations | Does not store anything derived |
| [model](model/AGENTS.md) | All calculations and checking their accuracy | Does not write texts, takes data only through `match_data` |
| [teams](teams/AGENTS.md) | Team pages, checking and saving agent texts, structure check | Does not write texts itself |
| [tactics](tactics/AGENTS.md) | Comparisons of Premier League formations and styles | Does not write descriptions |
| [forecast](forecast/AGENTS.md) | Match forecast, cards and corners report, agents' work procedure | Does not change team texts |
| [checks](checks/links.py) | Links and references, language of stored files | Does not change anything |

`teams`, `tactics` and `forecast` depend on `match_data`, `model` and `context`. `match_data` reads the coach texts of `context` to know which careers to download. `tactics` and `forecast` also reuse helpers of `teams`.

## Data flow

```
Premier League API ─────┐              ┌→ final facts → docs/seasons ─┐
Premier League Fantasy ─┼→ --refresh → .cache ─────────────────────────┴→ match_data readers → model ─┬→ team pages ──┐
Fantasy archive ────────┘                                                                             ├→ docs/tactics ┼→ agent → forecasts/<match>.md
                                                                                                      └→ forecast ────┤
Coach and profile drafts → --save → docs/teams ───────────────────────────────────────────────────────────────────────┘
News → morale review → data/morale ─┐
Match, card and corner notes ───────┼→ forecast → forecasts/runs/<number>.json
BetKing prices ─────────────────────┘
```

What goes where is decided by the [data rule](../docs/rules/data.md#what-is-stored). `--refresh` and a forecast go online first and then calculate from what was saved. Readers take a finished match from `docs/seasons` and look into `.cache` only for what is not stored there. Every other reader works offline, so a page shows the same numbers until the next refresh. Results are kept in memory for one process. Two derived things are written to files: the comparisons in `docs/tactics`, with their date, and `.cache/expected-<first season>-*.json`, the goals the model expected before each past match.

Code calculates the numbers, the agent draws the conclusions. So a pre-match update does not wipe the analysis, and the agent does not rewrite statistics by hand.

## Cache

Match data stays forever only if saved at least two days after the game, season data if saved after 15 July. Until then, tables, injuries and played matches are refreshed hourly, lineups of a match within three hours of kickoff on every refresh. The `.cache` folder can be deleted: the first `--refresh` downloads again what is not in `docs/seasons` and then leaves the marker `complete-download`. Without the marker the next refresh repeats the whole download, which skips what is already saved. The folder does not go into git.

If a source fails, nothing is calculated and the command names the address. Responses that arrived before the failure stay saved, so new and old ones are mixed. The marker `unfinished-refresh` names the teams until their refresh succeeds. While it exists, pages carry a warning and `.cache/expected-*.json` is not written. A refresh that failed stores no new facts. Repeat the refresh before reading pages.

Agent texts and forecast runs cannot be downloaded again. They are files in git, so commit them.

## Where to add new things

- A new source: an address in `services/match_data/snapshots.py`, its download in `download.py`, a row in [sources](../docs/rules/sources.md) and in [links](../docs/links.md).
- A new fact from a source: a reader in `match_data` that takes it from the saved response. If it is [final](../docs/rules/data.md#what-is-stored), also keep it in `facts.py`: a statistic is one name in `STATS` of `stored.py`, anything else is a part of a match. Describe it in [the list of fields](../docs/seasons/README.md#fields).
- A new team metric: in the relevant `services/teams` module.
- A new team page: a module in `services/teams` with `render`, a row in `PAGES` and a template in `docs/templates/team`.
- A new forecast factor: in `services/model` together with a check in `checks.py`. It goes into the calculation only if it reduces the standard error on past matches.
- A new bet market: a label in `services/match_data/betking.py` and a chance in `services/model/markets.py`, following the [betting rule](../docs/rules/betting.md).
- A new formation: a file in [docs/tactics](../docs/tactics/README.md#formations) named after it, the pages will link to it. A new style also needs a trait in `services/model/styles.py`.
- A new team: follow the [rule](../docs/rules/team-docs.md#a-new-team), no code changes needed.
- An agent role: a file in `services/forecast/agents`, with thin [host configurations](forecast/AGENTS.md#roles) pointing to it.
