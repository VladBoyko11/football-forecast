# tactics

`python3 -m services.tactics` lists what there is, `python3 -m services.tactics low-block 4-2-3-1` prints descriptions, `python3 -m services.tactics formations styles` prints the comparisons.

- The comparisons are calculated from the stored matches on every request, so there is nothing to refresh.
- The descriptions are written by the agent and stored in the [database](../database/AGENTS.md). To add or correct one: `python3 -m services.tactics --save <draft>.json` with the fields `slug`, `kind` (`formation` or `style`), `title`, `recognised_by`, `summary`, `strengths`, `weaknesses`, `matchups`, `advice`. It updates `data/context.json`.
- The thresholds for the tables, meaning how many matches are enough, are constants at the top of `__main__.py`.
