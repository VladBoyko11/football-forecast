# Before kick-off

Research both teams in one pass per topic. Work independently. If delegation is permitted and necessary, assign each topic to one assistant once per fixture. Avoid duplicating the assistant’s research.

## Shared sample for both analysts

- For each club, select its last 10 completed Premier League games of the current season before the fixture kicks off. Use actual kick-off times to account for rescheduled games. If fewer than 10 are available, use them all. Let K be the number selected for that club.
- Reuse the same fixture IDs for form, team statistics, lineups, roles, FPL ratings and shot projections. Fetch a match shared by both samples only once. Never fill gaps with older matches. If K = 0, skip the club’s calculations.
- Separately consider the last 5 Premier League meetings between the teams, including previous seasons if needed. Use fewer if necessary. Keep the club samples unchanged and avoid counting a meeting twice.

### Responsibilities

- **lineup-analyst** — Use the shared sample to complete “Lineups”. Return a brief summary, the regular XI index, FPL-based ratings, changes and data gaps.
- **match-analyst** — Use the shared sample to complete “Team statistics”. Assess form, current league position, motivation, fixture schedule, rest days and fatigue. Check the referee separately as described below.

## Lineups

### Sources

Fetch fresh Fantasy Premier League (FPL) data. Process it in memory without writing data, caches or logs.

- Use the public FPL API (`fantasy.premierleague.com/api`). Get player, position and club identifiers from `bootstrap-static/` and select matches from `fixtures/`. Exclude season totals from player profiles.
- For positional comparisons, apply the last 10 games rule to every Premier League club. Fetch `event/{id}/live/` once per relevant gameweek for the whole league. If a club played twice in a gameweek or you need match-level detail, use the `fixture` field in the `history` array from `element-summary/{id}/`. Never add gameweek totals to individual match figures.
- Sum each player’s `minutes`, `starts`, `bps`, `expected_goals` and `expected_assists` only for the selected matches played for the relevant club. Do not substitute price, ownership, bonus points or total FPL points for BPS.
- Check starting XIs, formations, actual roles and substitutions against official league or club match reports. Verify injuries, bans and doubts against club news. Give the official team sheet priority for starters and substitutes. Until it is published, label the lineup and its ratings as projected.
- If FPL data is missing, identify the gap, report verified lineup facts and omit unavailable numerical ratings. Never present a personal estimate as an FPL-based calculation.

### Player and team strength from FPL data

1. For each player with positive minutes `m`, calculate `B = 90 × bps / m`. For each FPL position (goalkeeper, defender, midfielder, forward), calculate the mean `μ` and population standard deviation `σ` of `B` using divisor N. Include in the reference group only players with at least `900/3420` of the highest minutes total across all club samples.
2. Calculate the project’s player rating as `R = 6.5 + 0.6 × ((B − μ) / σ) × m / (m + 1500)`. Limit it to 3–10. Leave it unknown if minutes or a reference group are unavailable or `σ` is zero. Individual ratings have low reliability when K ≤ 10. Within a position, 6.5 represents an average regular starter, 7.1 or more a strong player and 7.7 or more one of the best.
3. For each club, average `R` by position group, weighting players by minutes for that club. Compare both teams’ units with league averages. Use the simple mean of all eleven ratings for both the regular XI and the match XI. Report match strength and the difference from the regular XI to two decimal places. Omit an XI’s average if any rating is missing. Report the difference only when both averages are available.
4. Estimate attacking contribution per 90 minutes separately. Using FPL totals for the selected matches, calculate `C = (90 × (xG + xA) + 600 × p) / (m + 600)`. Use `p` of 0 for goalkeepers, 0.08 for defenders, 0.22 for midfielders and 0.42 for forwards. If at least five complete lineups are available, compare the match XI’s total `C` with the mean total for verified starting XIs in the sample. If xG or xA is missing, leave the contribution unknown. State coverage for incomplete data.

### Regular XI and key players

- Fill the club’s most frequent formation in the sample with eleven distinct players. Prioritise familiarity with the position, then FPL starts, starts in that role and minutes, in that order. Break ties with the higher `R`. Account for lasting role changes and managerial changes. Exclude players who have left, but keep temporarily injured or suspended regulars.
- A key player must have played at least 25% of the club’s available minutes (`90 × K`) and meet at least two of four criteria. These are starting at least 60% of K games, ranking in the top five for `R`, top three for `C` or top three for minutes. Rank current players who meet the minutes threshold. Each key player’s weight equals the number of criteria met.
- Compare the match XI with every verified starting XI in the K games. Highlight changes since the previous league game. Identify key starters, substitutes, absentees, returning players and role changes. Compare each important absentee with their replacement by `R`, `C` and tactical duties.

### Regular XI index

Report the overlap with the regular XI as `N/11`. Separately calculate a weighted percentage for each team.

- **50% regularity.** Average `N/11` and the ratio of total starts across K games for the match XI to total starts for the regular XI. Cap the ratio at 1.
- **30% key players.** Divide the combined weight of key players starting the match by the weight of all key players at the club.
- **20% role fit.** Average the scores for actual positions in the formation. Apply the first matching rule. The most frequent role or one with ≥50% of starts scores 1, a familiar role (≥3 starts or ≥25%) scores 0.85, an adjacent role 0.6 and any other role 0. Exclude players with fewer than three starts from this component.

Divide the sum of weighted scores by the sum of available weights and multiply by 100. If the formation is unknown, no key players qualify or a component lacks data, omit the corresponding weight and flag the partial estimate. Require two full XIs and regularity data to calculate the index. Round to a whole number. Classify the XI as regular at 80% or above, near-regular at 65–79%, mixed at 50–64% and reserve below 50%.

The index measures how closely the team matches its own regular XI. Compare teams using FPL-based ratings of their match XIs and position groups. State whether changes strengthen or weaken the team and whether the effect is minor, moderate or substantial. BPS reflects collective defensive performance and captures only some off-the-ball work.

## Team statistics

Use only the home side’s home games and the visitors’ away games within their respective K matches for venue splits. Do not select separate samples of 10 home or away games.

- Collect figures for each match. Calculate per-game averages overall and by venue as above. Include goals scored and conceded, xG and xGA, shots taken and allowed, corners for and against, yellow cards and red cards.
- Count shots on target, off target and blocked over 90 minutes plus stoppage time.

Consider sample size, opposition strength, lineup changes and the relevance of older head-to-head results. Flag missing data.

## Referee

- For every fixture, verify the appointed on-field referee against the latest official Premier League or PGMOL announcement, including any replacements. If unconfirmed, report this and make no referee-specific adjustment.
- Use completed Premier League matches officiated by that referee in the current season before kick-off. Report the sample size and compare fouls, yellow cards, red cards and penalties awarded per game with league averages for the same period. For relevant lines, check hit rates using the bookmaker’s settlement rules where possible.
- Before ranking picks, weigh the referee’s tendencies alongside both teams’ discipline, playing styles and expected match tempo. Explain any material effect on market choice, line and estimated probability, especially for cards, fouls and penalties. Avoid double-counting shared games. Give small samples and rare events little weight and flag missing data.

## Shots

For the hosts, average their home shots taken and the visitors’ away shots allowed. For the visitors, average their away shots taken and the hosts’ home shots allowed. If a venue sample is empty, use the relevant club’s overall average across K games and disclose the substitution.

Compare the estimates with both teams’ overall figures for the selected matches. Adjust for expected tempo, pressing, quick transitions, fatigue and lineups. Add the two estimates and round the total to the nearest whole number. Flag uncertainty if statistics are missing.

## Decision

1. Match each lineup to its game statistics. Compare shots, xG and xGA for similar XIs with and without key players. Account for opposition strength, venue and sample size. Weigh FPL-based starting strength, advantages by position group, changes in attacking contribution, form, tactics and workload. Avoid counting an absence twice or treating the regular XI index as a win probability. Always give the most likely score after 90 minutes plus stoppage time, home team first.
2. For every match, compare singles and same-match BetKing Bet Builder combinations in one ranking. Review the available markets for this fixture, including results, goals, corners, shots, shots on target and cards, both match and team totals. Compare alternative lines against the sample distribution, venue splits, projected lineups and expected tempo. Distinguish shots from shots on target and yellow cards from all cards or booking points. Choose lines individually without a default threshold or combination.
   - Assess how likely all legs are to win together. Check how often they occurred together in the same sample games when data permits. Account for how the score and tempo affect each leg. Never assume independence or multiply individual probabilities or odds.
   - For each ranked pick, report your own estimated chance of winning as a whole percentage. Base it on match statistics, lineups and the expected match scenario. Estimate it independently of bookmaker odds. For a Bet Builder, give one joint probability for all legs winning together.
   - Give up to three of the strongest distinct picks in descending order, with no quota by type. Each combination counts as one pick. Lead with the most likely well-supported outcome. For similarly likely options, prefer the more attractive odds after accounting for risk. Avoid repeating one scenario through similar lines or a combination and its individual legs.
3. Use [Chrome DevTools MCP](AGENTS.md) to check candidate odds on the BetKing match page before finalising the ranking. Recommend only verified decimal odds of 1.20 or higher for the complete pick. Apply the threshold to the combined price for a Bet Builder.
   - Use the `$chrome-devtools-check` skill when available, with a separate tab and explicit `pageId` for each parallel fixture. If the skill is unavailable, use Chrome DevTools MCP directly.
   - Open the BetKing sportsbook without signing in. Wait for events to load and find the team using site search or the Premier League section. Open the fixture and verify the competition, date, time and team order.
   - Verify the market, period, selection and line where applicable. Quote only the odds currently displayed beside the exact selection. Search results, raw HTML and previous forecasts cannot confirm a price. Never add a pick to the bet slip or place a bet.
   - Use the Bet Builder preview to verify that all legs are allowed together without adding anything to the bet slip. Exclude incompatible combinations. Quote only the single combined price displayed for all exact legs. Exclude combinations without verified compatibility and a verified combined price.
   - If Chrome DevTools MCP is unavailable or verification fails, explain the gap and omit unverified picks. If fewer than three qualify, give only those that qualify.
4. For each pick, explain which statistics from the sample, lineup details or tactical factors support it and how it could lose. A score prediction alone is insufficient. If data is limited or the lineup uncertain, disclose the limitation and label each affected pick “low confidence”.

## Reply in Ukrainian

Translate the labels and placeholders below into Ukrainian when responding.

**Score** — {home}:{away}\
**Match outlook** — {expected tempo and the factors behind it}\
**Referee** — {name or unconfirmed, sample size, relevant comparison with league averages and impact on picks}\
**Total shots** — about {combined shots by both teams}

### Lineup briefing

Use one or two short sentences per team. Give the overlap as a count and percentage, for example “9/11 (82%)”. Mention only decisive changes, key players and the effect on a specific unit.

- **{Home team}** — {confirmed or projected XI}, {N}/11 regulars ({Y}%), index {X}%, FPL-based strength {R}/10 ({±Δ} vs regular XI), {M of K matches verified}. {Key starters, substitutes, absentees or returnees, what changed and the likely impact}.
- **{Away team}** — {confirmed or projected XI}, {N}/11 regulars ({Y}%), index {X}%, FPL-based strength {R}/10 ({±Δ} vs regular XI), {M of K matches verified}. {Key starters, substitutes, absentees or returnees, what changed and the likely impact}.

### Top 3 picks for this match

Repeat this block for each qualifying pick in rank order.

**Pick #{rank}** — {single or Bet Builder} · {each selection with period and line, joined by AND}\
**Estimated win probability** — {your estimate for the whole pick}%\
**BetKing odds** — {verified price of at least 1.20 for the whole pick}\
**Rationale** — {decisive facts, main risk and material limitations. For a combination, explain why all legs can win together and which is most at risk.}
