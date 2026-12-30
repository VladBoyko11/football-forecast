# teams

`python3 -m services.teams <team> <page>[#section]` builds a page from stored facts and saved responses and prints it. What the pages contain, how texts are saved and how references look is in the [rule](../../docs/rules/team-docs.md).

- Each page built by the code has a module of the same name with a `render` function (`head_to_head.py` for `head-to-head`); the list is `PAGES` in `__main__.py`. `profile` is the stored text of the team analyst.
- `sections.py` cuts one section out of a page by its heading anchor.
- `--refresh` [downloads](../match_data/AGENTS.md) new data of the named teams, the first time every club and season. If a source does not respond, the command names it. Repeat the refresh before reading pages.
- For a [post-match update](../forecast/agents/updater.md), add `--fresh-schedule` to the refresh.
- `--save` checks an agent's text and writes it to [docs/teams](../../docs/teams/README.md), a morale review to `data/morale`. A text with errors changes nothing.
- `structure.py` checks the sections and columns of each team's pages against the [templates](../../docs/templates/README.md#team). If you change a section in the code, change the template too.
- The explanation of the tables is part of the page, so describe any change to a calculation there straight away.
