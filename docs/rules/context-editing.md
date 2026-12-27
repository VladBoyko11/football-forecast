# Context editing

Write only in [English](language.md). Every fact or rule has one owner file. Elsewhere, put a link to it, not a copy of the text.

1. Find the owner of the topic through the [documentation index](../README.md) or the [rules](README.md). If there is an owner, edit it.
2. If there is no owner, create a file in `docs`, add it to the [index](../README.md) and to the table in [AGENTS.md](../../AGENTS.md#documentation). Also add a new rule to the [list of rules](README.md).
3. Write links relative to the file they are in. Put commands, template paths and files that do not yet exist in `backticks`.
4. Replace an outdated decision rather than adding a new one next to it.
5. Every new file must be reachable from [AGENTS.md](../../AGENTS.md#where-to-look), and a fact about a team must be no more than two links away. Link to the section, not the whole file.
6. Run `python3 -B docs/check_language.py` and `python3 -B docs/check_links.py`. The second one shows broken links, non-existent headings, file mentions without a link and files with no path to them.

Past forecasts in [forecasts](../../forecasts/README.md) are history, do not rewrite them.
