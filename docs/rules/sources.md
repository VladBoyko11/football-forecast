# Sources

Checked on 26.12.2026: availability, content and `robots.txt`. Add a new source here before first use. This page says what is allowed and what is not. Which exact page answers which question is in [links](../links.md).

## Data for the code

| Source | What we take | Limits |
|---|---|---|
| [Premier League API](https://www.premierleague.com), `sdp-prem-prod.premier-league-prod.pulselive.com/api` | Team matches in all competitions, tables with home and away, match and season statistics, half-time scores, minutes of goals, referees, text commentary, xG, big chances, shots from the box, entries, saves, pressing, lineups, formations, substitutions, cards, coaches, squad sheets | There is no public documentation, the addresses may change. xG exists for the Premier League, not for cups or Europe |
| [Premier League Fantasy](https://fantasy.premierleague.com), `fantasy.premierleague.com/api` | Injuries, suspensions, chance of playing, date of the news, takers of penalties, corners and free kicks, joining date, players' xG and xA, form, yellow cards | Only Premier League players and statistics. News without details, sometimes late |
| [BetKing](https://betkings.com.ua), the new address of `betking.com.ua` | Pre-match prices for the [best bet](betting.md) and settlement rules | Code never requests it. `robots.txt` closes addresses with parameters, and the price interface does not answer with rules for robots, so the agent only reads an open match page in the browser on the user's request |
| [Fantasy archive](https://github.com/vaastav/Fantasy-Premier-League), MIT licence | BPS, minutes, xG and xA of every Premier League player for the 2024/25 and 2025/26 seasons, for the [rating](ratings.md), [team strength](forecast.md#team-strength) and model testing | Updated three times a season, so the current season is taken from Fantasy directly |

The first two sources belong to the Premier League, need no key, and share the same club and player ids. The project uses them for personal use, moderately and with a cache. Do not publish copies of the data: this repository is public, so the [stored facts](../seasons/README.md) stay on this computer and out of git.

The Premier League API allows 300 requests a minute and then responds with HTTP 429. The code waits and retries itself, but update one or two teams at a time. The first run on an empty cache is about 9,600 responses. At the limit of the source, 300 requests a minute, that takes about 35 minutes, because formations, styles, xG, cards, corners and the coaches' careers need several seasons. After that the cache works, final facts are [stored](../seasons/README.md) and not requested again, and a refresh of two clubs usually takes under a minute. An interrupted first download is repeated from where the cache ends.

### Gaps

The Premier League data set lacks the 2023/24 Championship matches. For that season only the available cup matches can be seen for second-tier clubs. Because of this the head-to-head history of two such clubs may be incomplete.

The Premier League API has no matches for: the Community Shield for 2021–2023, the UEFA Super Cup for all years except 2024, the 2025 summer Club World Cup, and Premier League clubs' European qualifying. So a season in which a team went out in qualifying is shown as "did not play".

The statistics leave out a count that equals zero, for example corners. `restarts.py` restores the zero when the opponent has a value. The Championship has almost no cards, corners or commentary, so recently promoted clubs have fewer matches with data.

The commentary names a goal after a corner, a free kick or a penalty. If it disagrees with the score or the type is unclear, the match is left out of set-piece totals.

For Conference League matches the source gives the starting line-up but not the formation. So they count towards players' starts and minutes, but not towards formations, units and roles.

## News sources

| Source | Used for | Reliability |
|---|---|---|
| [Newcastle United](https://www.newcastleunited.com) | Press conferences, injuries, lineup, transfers | Official |
| [Manchester City](https://www.mancity.com) | The same. Returns HTTP 403 to automated requests, so it is read only through web search | Official |
| [Manchester United](https://www.manutd.com/en/news) | The same | Official |
| [Chelsea](https://www.chelseafc.com/en/news) | The same | Official |
| [Crystal Palace](https://www.cpfc.co.uk/news/) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Arsenal](https://www.arsenal.com/news) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Tottenham Hotspur](https://www.tottenhamhotspur.com/news/) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Liverpool](https://www.liverpoolfc.com/news) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Brentford](https://www.brentfordfc.com/en/news) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Brighton](https://www.brightonandhovealbion.com/news) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Leeds United](https://www.leedsunited.com/en/news) | Press conferences, lineup, injuries and transfers. Checked 27.12.2026 | Official |
| [Premier League news](https://www.premierleague.com/en/news) | Lineups, manager analysis, suspensions | Official |
| [UEFA](https://www.uefa.com) | European competitions: lineups, suspensions | Official |
| [Sky Sports](https://www.skysports.com/football) | Pre-match team news, coaches' comments | Major outlet |

For the [coach profile](coach.md) you may also use [Wikipedia](https://en.wikipedia.org) for dates and trophies, [Coaches' Voice](https://www.coachesvoice.com) (answered HTTP 403 to automated requests on 29.12.2026) and [Total Football Analysis](https://totalfootballanalysis.com) for formations and style, [Sports Mole](https://www.sportsmole.co.uk/football) and [FourFourTwo](https://www.fourfourtwo.com) for analysis of the current team's play. `robots.txt` checked 27.12.2026.

For [morale](morale.md) and the reasons why a player is [not starting](lineups.md#lineup-quality), these outlets are also allowed, their `robots.txt` checked 27.12.2026: [Independent](https://www.independent.co.uk/sport), [Standard](https://www.standard.co.uk/sport), [Telegraph](https://www.telegraph.co.uk/football), [Irish Examiner](https://www.irishexaminer.com/sport), [NBC Sports](https://www.nbcsports.com/soccer), [CBS Sports](https://www.cbssports.com/soccer), [Goal](https://www.goal.com/en), [90min](https://www.90min.com), [Football365](https://www.football365.com), [Sports Illustrated](https://www.si.com/soccer), [Fox Sports](https://www.foxsports.com/soccer), [beIN Sports](https://www.beinsports.com/en-us/soccer), [FourFourTwo](https://www.fourfourtwo.com), [theScore](https://www.thescore.com), [Sports Mole](https://www.sportsmole.co.uk/football), [TEAMtalk](https://www.teamtalk.com), [LiveScore](https://www.livescore.com), [All Football](https://m.allfootballapp.com). TEAMtalk and Sports Mole often publish rumours, so present them as “reportedly”. If you need another one, check it with the command `python3 -m services.match_data.robots <url>` and add it here.

Independent, Standard and Telegraph are not blocked by `robots.txt`, but Claude's web search does not show them. Do not work around this; find the same story at another outlet.

An outlet that is not listed here is only a hint about where to look for confirmation: do not link to it in the documents. The code checks the links in the morale and coach texts against this list and rejects unknown outlets. A link to an excluded site is refused in every analyst note, and in a team draft unless the club's stored texts already have it. For other teams, add their official websites when [adding a team](team-docs.md#a-new-team).

## Possible later additions

| Source | Why | What is needed |
|---|---|---|
| [football-data.org](https://www.football-data.org) | A backup source of matches and tables with documentation | A free key, created by Vladislav |
| [openfootball](https://github.com/openfootball/football.json) | An open set of Premier League results for checking figures | Nothing, the files are on GitHub |

## Excluded sources

| Source | Reason |
|---|---|
| football-data.co.uk | `robots.txt` blocks Anthropic's robots |
| ESPN | the same |
| BBC Sport | the same |
| Transfermarkt | the same |
| Yahoo Sports | the same |
| dave.sport | the same |
| Coventry City website (`ccfc.co.uk`) | Blocks Anthropic's robots, checked 27.12.2026. Take news from the Premier League and allowed outlets |
| Aston Villa (`avfc.co.uk`) and Sunderland (`safc.com`) websites | Block Anthropic's robots, checked 27.12.2026. Take news from the Premier League and allowed outlets |
| Ipswich Town website (`itfc.co.uk`) | Blocks Anthropic's robots, checked 29.12.2026. Links stored before that day stay valid. Take news from the Premier League and allowed outlets |
| Bournemouth (`afcb.co.uk`), Everton (`evertonfc.com`), Fulham (`fulhamfc.com`) and Hull City (`wearehullcity.co.uk`) websites | the same |
| Nottingham Forest website, Nottingham Post | the same. Take club news from Sky Sports, the Premier League website and other allowed outlets |
| Guardian, Reuters, AP, Al Jazeera, The Athletic, talkSPORT, Manchester Evening News, Chronicle Live, Flashscore | the same |
| FBref | Blocked by a bot check |
| Sofascore | Refuses automated requests |
| Understat | Serves data only to a page in a browser, and xG is already in the Premier League API |
