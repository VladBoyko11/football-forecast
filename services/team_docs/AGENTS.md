# team_docs

`python3 -m services.team_docs <team> [<team> …]` writes the data files into the team folder: `form.md`, `squad.md`, `lineups.md`, `ratings.md`, `morale.md`, `coach.md`, `tactics.md`, `events.md`, `europe.md`, `head-to-head.md`, `seasons.md`. Each file has a module of the same name with a `render` function; the list is `PAGES` in `__main__.py`. What they contain is in the [rule](../../docs/rules/team-docs.md).

- The command first refreshes the [database](../database/AGENTS.md), which feeds `events.md` and keeps the history of news.
- The files of all named teams are prepared first, then written. If a source did not respond, the old files remain.
- The code does not change the team's `README.md`. If it is missing, it creates a stub from the [template](../../docs/templates/team/README.md).
- `morale.json` and `coach.json` are written by agents. If a file has an error, the code names it and changes nothing.
- `structure.py` checks the files, sections and columns of each team against the [templates](../../docs/templates/README.md#team). If you change a section in the code, change the template too.
- The code itself adds the “Related” line with links to neighbouring files.
- The explanation of the tables lives in the files themselves, so describe any change to a calculation there straight away.
