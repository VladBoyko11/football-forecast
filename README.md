# Premier League forecasts

Open the project in Codex or Claude Code with web search enabled and ask for a forecast, for example, “Arsenal vs Chelsea, match forecast”. List the home team first and include the date if needed.

The [main agent](AGENTS.md) uses Fantasy Premier League data to assess the strength of each starting XI and how closely it matches the club’s regular XI. It explains the impact of changes and predicts the score and total shots. Following the [forecast procedure](forecast.md), it suggests one or two bets, checks the odds on BetKing and explains the risks. All match data and the response stay in the chat.

## Premier League · 2026/27

- [Arsenal](docs/epl/arsenal.md)
- [Aston Villa](docs/epl/aston-villa.md)
- [Bournemouth](docs/epl/bournemouth.md)
- [Brentford](docs/epl/brentford.md)
- [Brighton](docs/epl/brighton.md)
- [Chelsea](docs/epl/chelsea.md)
- [Coventry City](docs/epl/coventry-city.md)
- [Crystal Palace](docs/epl/crystal-palace.md)
- [Everton](docs/epl/everton.md)
- [Fulham](docs/epl/fulham.md)
- [Hull City](docs/epl/hull-city.md)
- [Ipswich Town](docs/epl/ipswich-town.md)
- [Leeds United](docs/epl/leeds-united.md)
- [Liverpool](docs/epl/liverpool.md)
- [Manchester City](docs/epl/manchester-city.md)
- [Manchester United](docs/epl/manchester-united.md)
- [Newcastle United](docs/epl/newcastle-united.md)
- [Nottingham Forest](docs/epl/nottingham-forest.md)
- [Sunderland](docs/epl/sunderland.md)
- [Tottenham Hotspur](docs/epl/tottenham-hotspur.md)

## Tactics

Open only the formation or playing style relevant to the question.

- [3-4-2-1](docs/tactics/3-4-2-1.md)
- [3-4-3](docs/tactics/3-4-3.md)
- [3-5-2](docs/tactics/3-5-2.md)
- [4-1-4-1](docs/tactics/4-1-4-1.md)
- [4-2-3-1](docs/tactics/4-2-3-1.md)
- [4-3-3](docs/tactics/4-3-3.md)
- [4-4-2](docs/tactics/4-4-2.md)
- [5-3-2](docs/tactics/5-3-2.md)
- [5-4-1](docs/tactics/5-4-1.md)
- [high-press](docs/tactics/high-press.md)
- [direct-play](docs/tactics/direct-play.md)
- [low-block](docs/tactics/low-block.md)
- [counter-attack](docs/tactics/counter-attack.md)
- [possession](docs/tactics/possession.md)
- [set-pieces](docs/tactics/set-pieces.md)

## Updates

When preparing a forecast, the agent automatically updates profiles for confirmed managerial changes and lasting changes in style. At the start of a new season, replace the club list and profiles without archiving them. To add a league, create a directory modelled on `docs/epl/`, add a section of links here and define how to select the league in AGENTS.md.
