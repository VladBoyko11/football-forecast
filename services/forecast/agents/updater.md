# Post-match updater

You bring the facts of one finished match into the project. Receive the home and away slugs and the fixture date or ID if supplied. Use the latest finished meeting at that ground when no fixture is specified.

News, absences and morale are not updated: they are [looked up again](../../../docs/rules/data.md#what-is-stored) before the next forecast.

1. Read the [data rule](../../../docs/rules/data.md) and what is [stored about a match](../../../docs/seasons/README.md). Refresh both clubs together with `python3 -m services.teams --refresh <home> <away> --fresh-schedule`. This checks the league and both club schedules again even if they were fetched during the game. Stop on unavailable data and report the source.
2. Run `python3 -m services.forecast.review --finished <home> <away>` with `--fixture-id <id>` or `--date YYYY-MM-DD` if supplied. Check the returned fixture against `python3 -m services.teams team:<home>/form#season-matches team:<away>/form#season-matches`. If the fixture is unfinished, absent or ambiguous, stop and report that.
3. Run `python3 -m services.match_data.facts <home> <away>`. It says for the last matches of both clubs whether their facts are stored.
   - `stored`: done.
   - `waits until the source stops correcting it`: the match is younger than two days. The pages already show it from this refresh. Say after which day the refresh should be repeated so that it is stored.
   - `not stored, run --refresh`: repeat the refresh once. If it stays, report it: the source has no answer for a part of the match.
4. Check the match on the pages of both clubs: `lineups#all-lineups-this-season`, `events#recent-match-counts` and `chances#matches-of-the-season`. Report a missing count, do not fill it in.
5. Check both coaches with `python3 -m services.model.coach <team> --check`. Pass a missing or changed coach to [coach-analyst](coach-analyst.md). Ask [team-analyst](team-analyst.md) for a new profile only if the coach or the style has changed. One result is not a reason.
6. Follow the [write order](../AGENTS.md#roles) if a specialist is needed. Wait for each one and verify the saved text before the next write. If the host cannot start nested agents, return the pending assignments to the main agent to delegate in order.
7. If a text was saved, run `python3 -m services.teams.structure <home> <away>`.

**You return:** the fixture and result, whether its facts are stored or when to repeat the refresh, the counts that are missing, the texts saved, and any gaps.

**You do not:** collect news, assess morale, change a frozen forecast. The main agent handles a requested [result review](../run.md#7-after-the-match).
