# Context editing

Write only in [English](language.md). Every fact or rule has one owner: a file, or a [team page](team-docs.md#pages) or tactics description in the database. Elsewhere, put a link to it, not a copy of the text.

1. Find the owner of the topic through the [rules index](README.md) or the [documentation table](../../AGENTS.md#documentation). If there is an owner, edit it.
2. If there is no owner, create a rule in `docs/rules` and add it to the [rules index](README.md) and to the list in [AGENTS.md](../../AGENTS.md#rules).
3. Write links relative to the file they are in. Put commands, template paths and files that do not yet exist in `backticks`. In texts, forecasts and tactics, point to stored pages with [references](team-docs.md#references).
4. Replace an outdated decision rather than adding a new one next to it.
5. Every new file must be reachable from [AGENTS.md](../../AGENTS.md#where-to-look), and a fact about a team must be one read command away. Link to the section, not the whole page.
6. Run `python3 -B -m services.checks.language` and `python3 -B -m services.checks.links`. The second one shows broken links and references, non-existent headings, file mentions without a link and files with no path to them.

Past forecasts in [forecasts](../../forecasts/README.md) are history, do not rewrite them.
