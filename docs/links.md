# Links by question

Which page answers which question. [Sources](rules/sources.md) says what is allowed, this page says where exactly to look. Every link was opened and allowed by `robots.txt` on 29.12.2026. Before adding one, run `python3 -m services.match_data.robots <url>` and open it.

Start with the project: the second column is a page and section of `python3 -m services.teams <team>`, or a command. Go online only for what it lacks: today's news, the referee, the line-ups.

| Question | In the project | Online |
|---|---|---|
| Fixtures and results | `form#season-matches`, `form#upcoming-matches` | [Premier League matches](https://www.premierleague.com/en/matches/premier-league/2026-27), [Sky Sports scores and fixtures](https://www.skysports.com/premier-league-scores-fixtures) |
| League table | `seasons#premier-league-by-season` | [Premier League table](https://www.premierleague.com/en/tables/premier-league) |
| How a team plays, in numbers | `tactics#style-of-play` | `stats` on the club page below: shots, possession, corners taken, cards |
| Statistics of one match | `form#season-matches` | Tab “Stats” of the [match page](#match-page) |
| Yellow and red cards | `python3 -m services.forecast.counts cards <home> <away>`, `events#recent-match-counts` | Tab “Stats”, part “Discipline”, and “Commentary” of the [match page](#match-page) |
| Who is suspended or one booking away | `squad#unavailable-or-doubtful`, `squad#player-form`, the cards report | [Suspended or close to a ban](https://www.premierleague.com/en/news/4425344) |
| Corners | `python3 -m services.forecast.counts corners <home> <away>`, `events#recent-match-counts` | Tab “Stats” of the [match page](#match-page) |
| Referee of a match | The cards report names the referee and their record | Tab “Match Info” of the [match page](#match-page), [appointments by matchweek](https://www.premierleague.com/en/referees) |
| Published lineup | `python3 -m services.model.lineup_quality <home> <away>` | Tab “Lineups” of the [match page](#match-page) |
| Expected lineup | `squad#expected-lineup` | [Sports Mole predicted lineups](https://www.sportsmole.co.uk/football/predicted-lineups/) |
| Who takes penalties, corners and free kicks | `squad#set-piece-takers` | Nothing to open, the source is the players' list [below](#premier-league-interface) |
| Big chances, shots from the box, goals by period, saves | `chances` | Tab “Stats” of the [match page](#match-page) |
| Earlier meetings of two teams | `head-to-head`, the forecast command | Matches of a club by season [below](#premier-league-interface) |
| Injuries | `squad#unavailable-or-doubtful` | [Premier League injury news](https://www.premierleague.com/en/latest-player-injuries), [Sports Mole injuries and suspensions](https://www.sportsmole.co.uk/football/injuries-and-suspensions/) |
| Team news and coach quotes | Not stored, look them up for every match | The club's row [below](#clubs), [Premier League news](https://www.premierleague.com/en/news), [Sky Sports Premier League news](https://www.skysports.com/premier-league-news) |
| Match preview | – | [Sports Mole previews](https://www.sportsmole.co.uk/football/preview/) |
| European matches | `europe#upcoming-european-matches` | UEFA fixtures and results: [Champions League](https://www.uefa.com/uefachampionsleague/fixtures-results/), [Europa League](https://www.uefa.com/uefaeuropaleague/fixtures-results/), [Conference League](https://www.uefa.com/uefaconferenceleague/fixtures-results/) |
| Formations and styles | [Tactics](tactics/README.md) | [Total Football Analysis](https://totalfootballanalysis.com), [FourFourTwo](https://www.fourfourtwo.com) |
| Players in past seasons | `ratings#player-ratings` | [Fantasy archive](https://github.com/vaastav/Fantasy-Premier-League) |
| Prices and settlement | [Betting rule](rules/betting.md#reading-the-line) | [BetKing sports book](https://betkings.com.ua/sports-book), [settlement rules](https://betkings.com.ua/rules-for-accepting-bids/). Only by hand in the browser, never from code |

## Match page

`https://www.premierleague.com/en/match/<fixture id>`, for example [Newcastle United – Nottingham Forest](https://www.premierleague.com/en/match/2645373). The fixture id is in the second line of every forecast draft. The tabs are drawn in a browser. A tool that reads only the text of a page sees an empty one and needs the interface below.

## Premier League interface

JSON without a key. Put the address after `https://sdp-prem-prod.premier-league-prod.pulselive.com/api`. At most 300 requests a minute, [limits and gaps](rules/sources.md#data-for-the-code).

| Question | Address | What to read |
|---|---|---|
| Matches of the league | `/v2/matches?competition=8&season=2026&_limit=100` | `matchId`, `kickoff` in London time, `homeTeam`, `awayTeam`, `period` |
| Matches of a club in every competition | `/v2/matches?team=<club id>&season=2026&_limit=100` | the same |
| Table, with home and away | `/v5/competitions/8/seasons/2026/standings?live=false` | `tables[0].entries` |
| Season totals of a club | `/v2/competitions/8/seasons/2026/teams/<club id>/stats` | `stats` |
| Statistics of a match | `/v3/matches/<fixture id>/stats` | `totalYelCard`, `totalRedCard`, `cornerTaken`, `expectedGoals`. A count of zero is left out |
| Cards, goals and substitutions with minutes | `/v1/matches/<fixture id>/events` | `cards[].type`: `Yellow`, `SecondYellow`, `StraightRed` |
| Referee | `/v1/matches/<fixture id>/officials` | the row with `type` `Referee`. HTTP 404 or no such row means not appointed yet |
| Lineups and formations | `/v3/matches/<fixture id>/lineups` | `home_team`, `away_team`, empty until about 75 minutes before kickoff |
| Text commentary | `/v1/matches/<fixture id>/commentary?_limit=100` | who won each corner and free kick |
| Coaches | `/v1/competitions/8/seasons/2026/managers?_limit=100` | `activelyManaging` is the club id |

A long list continues at `&_next=<pagination._next>`. A season is named by its first year, 2026 is 2026/27. Competitions: 8 Premier League, 1 FA Cup, 2 League Cup, 5 Champions League, 6 Europa League, 1125 Conference League, 10 Championship.

Players' availability and chance of playing: `https://fantasy.premierleague.com/api/bootstrap-static/`, fields `status`, `news`, `chance_of_playing_next_round`, `yellow_cards`, `team_join_date`, `penalties_order`, `corners_and_indirect_freekicks_order`, `direct_freekicks_order`. The matches of one player: `https://fantasy.premierleague.com/api/element-summary/<id from the first list>/`.

## Clubs

The id works in both interfaces. On the Premier League page replace the last word `overview` with `news`, `matches`, `squad` or `stats`.

| Club | Folder | Id | Official site | Premier League | Sky Sports | Sports Mole |
|---|---|---|---|---|---|---|
| Arsenal | `arsenal` | 3 | [news](https://www.arsenal.com/news/all/1) | [overview](https://www.premierleague.com/en/clubs/3/arsenal/overview) | [Sky](https://www.skysports.com/arsenal) | [Sports Mole](https://www.sportsmole.co.uk/football/arsenal/) |
| Aston Villa | `aston-villa` | 7 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/7/aston-villa/overview) | [Sky](https://www.skysports.com/aston-villa) | [Sports Mole](https://www.sportsmole.co.uk/football/aston-villa/) |
| Bournemouth | `bournemouth` | 91 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/91/bournemouth/overview) | [Sky](https://www.skysports.com/bournemouth) | [Sports Mole](https://www.sportsmole.co.uk/football/bournemouth/) |
| Brentford | `brentford` | 94 | [news](https://www.brentfordfc.com/en/news) | [overview](https://www.premierleague.com/en/clubs/94/brentford/overview) | [Sky](https://www.skysports.com/brentford) | [Sports Mole](https://www.sportsmole.co.uk/football/brentford/) |
| Brighton | `brighton` | 36 | [news](https://www.brightonandhovealbion.com/all-latest-news) | [overview](https://www.premierleague.com/en/clubs/36/brighton-and-hove-albion/overview) | [Sky](https://www.skysports.com/brighton-and-hove-albion) | [Sports Mole](https://www.sportsmole.co.uk/football/brighton-and-hove-albion/) |
| Chelsea | `chelsea` | 8 | [news](https://www.chelseafc.com/en/news) | [overview](https://www.premierleague.com/en/clubs/8/chelsea/overview) | [Sky](https://www.skysports.com/chelsea) | [Sports Mole](https://www.sportsmole.co.uk/football/chelsea/) |
| Coventry City | `coventry-city` | 9 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/9/coventry-city/overview) | [Sky](https://www.skysports.com/coventry-city) | [Sports Mole](https://www.sportsmole.co.uk/football/coventry-city/) |
| Crystal Palace | `crystal-palace` | 31 | [news](https://www.cpfc.co.uk/news/) | [overview](https://www.premierleague.com/en/clubs/31/crystal-palace/overview) | [Sky](https://www.skysports.com/crystal-palace) | [Sports Mole](https://www.sportsmole.co.uk/football/crystal-palace/) |
| Everton | `everton` | 11 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/11/everton/overview) | [Sky](https://www.skysports.com/everton) | [Sports Mole](https://www.sportsmole.co.uk/football/everton/) |
| Fulham | `fulham` | 54 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/54/fulham/overview) | [Sky](https://www.skysports.com/fulham) | [Sports Mole](https://www.sportsmole.co.uk/football/fulham/) |
| Hull City | `hull-city` | 88 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/88/hull-city/overview) | [Sky](https://www.skysports.com/hull-city) | [Sports Mole](https://www.sportsmole.co.uk/football/hull-city/) |
| Ipswich Town | `ipswich-town` | 40 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/40/ipswich-town/overview) | [Sky](https://www.skysports.com/ipswich-town) | [Sports Mole](https://www.sportsmole.co.uk/football/ipswich-town/) |
| Leeds United | `leeds-united` | 2 | [news](https://www.leedsunited.com/en/news) | [overview](https://www.premierleague.com/en/clubs/2/leeds-united/overview) | [Sky](https://www.skysports.com/leeds-united) | [Sports Mole](https://www.sportsmole.co.uk/football/leeds-united/) |
| Liverpool | `liverpool` | 14 | [news](https://www.liverpoolfc.com/news) | [overview](https://www.premierleague.com/en/clubs/14/liverpool/overview) | [Sky](https://www.skysports.com/liverpool) | [Sports Mole](https://www.sportsmole.co.uk/football/liverpool/) |
| Manchester City | `manchester-city` | 43 | answers HTTP 403, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/43/manchester-city/overview) | [Sky](https://www.skysports.com/manchester-city) | [Sports Mole](https://www.sportsmole.co.uk/football/man-city/) |
| Manchester United | `manchester-united` | 1 | [news](https://www.manutd.com/en/news) | [overview](https://www.premierleague.com/en/clubs/1/manchester-united/overview) | [Sky](https://www.skysports.com/manchester-united) | [Sports Mole](https://www.sportsmole.co.uk/football/man-utd/) |
| Newcastle United | `newcastle-united` | 4 | [news](https://www.newcastleunited.com/en) | [overview](https://www.premierleague.com/en/clubs/4/newcastle-united/overview) | [Sky](https://www.skysports.com/newcastle-united) | [Sports Mole](https://www.sportsmole.co.uk/football/newcastle-united/) |
| Nottingham Forest | `nottingham-forest` | 17 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/17/nottingham-forest/overview) | [Sky](https://www.skysports.com/nottingham-forest) | [Sports Mole](https://www.sportsmole.co.uk/football/nottingham-forest/) |
| Sunderland | `sunderland` | 56 | refuses robots, use the pages on the right | [overview](https://www.premierleague.com/en/clubs/56/sunderland/overview) | [Sky](https://www.skysports.com/sunderland) | [Sports Mole](https://www.sportsmole.co.uk/football/sunderland/) |
| Tottenham Hotspur | `tottenham-hotspur` | 6 | [news](https://www.tottenhamhotspur.com/news/) | [overview](https://www.premierleague.com/en/clubs/6/tottenham-hotspur/overview) | [Sky](https://www.skysports.com/tottenham-hotspur) | [Sports Mole](https://www.sportsmole.co.uk/football/spurs/) |

Sports Mole often publishes rumours, so present them as “reportedly”. Clubs whose sites refuse robots are in the [excluded sources](rules/sources.md#excluded-sources): never open those pages, even from a link on an allowed site.
