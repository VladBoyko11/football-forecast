"""Ratings of the players: ratings.md."""
from statistics import mean

from services.match_data.analysis import player_seasons
from services.match_data.clubs import CLUBS
from services.match_data.markdown import MISSING, number, table
from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, season_name, team_matches
from services.match_data.squads import fantasy_players, team_lineups
from services.model.ratings import AVERAGE, RECENT, league_ratings

LINES = (('GK', 'Goalkeepers'), ('DF', 'Defence'), ('MF', 'Midfield'), ('FW', 'Forwards'))
TOP = 5


def one(value):
    return number(value, 1)


def change(rating):
    if None in (rating.current, rating.before):
        return MISSING
    return f'{round(rating.current - rating.before, 1) + 0.0:+.1f}'


def ratings_table(ratings, full_names):
    return table(
        ['Player', '**Rating**', 'This season', 'Previous seasons', 'Difference', 'Conclusion', f'Last {RECENT}',
         *(season_name(season) for season in PAST_SEASONS), 'xG+xA per match', 'Minutes', 'Reliability'],
        [(full_names.get(rating.player_id, rating.name), f'**{one(rating.estimate)}**', one(rating.current), one(rating.before),
          change(rating),
          rating.verdict, one(rating.recent), *(one(rating.seasons.get(season)) for season in PAST_SEASONS),
          number(rating.creation), rating.minutes, rating.reliability) for rating in ratings])


def line_strength(ratings, team_id, position):
    """Average the ratings of a line by minutes of this season."""
    players = [rating for rating in ratings if rating.team_id == team_id and rating.position == position and rating.minutes]
    minutes = sum(player.minutes for player in players)
    return sum(player.estimate * player.minutes for player in players) / minutes if minutes else None


def lines_table(ratings, club):
    rows = []
    for position, title in LINES:
        strengths = {other.id: line_strength(ratings, other.id, position) for other in CLUBS}
        known = sorted((value for value in strengths.values() if value is not None), reverse=True)
        own = strengths[club.id]
        rows.append((title, number(own), number(mean(known)), known.index(own) + 1 if own is not None else MISSING))
    return table(['Unit', 'Rating', 'Premier League average', 'Rank out of 20'], rows)


def render(club):
    ratings = league_ratings(recent_for=club.id)
    own = sorted((rating for rating in ratings if rating.team_id == club.id), key=lambda rating: -rating.estimate)
    lineups = team_lineups([match for match in team_matches(club.id, CURRENT_SEASON) if match.finished], club.id)
    full_names = {player_id: player.name for player_id, player in player_seasons(lineups).items()}
    rated = {rating.player_id for rating in own}
    unrated = [f"{raw['first_name']} {raw['second_name']}" for raw in fantasy_players()
               if str(raw['team_code']) == club.id and raw['status'] != 'u' and str(raw['code']) not in rated]
    creators = sorted((rating for rating in own if rating.minutes), key=lambda rating: -rating.creation)[:TOP]
    sections = '\n\n'.join(
        f'### {title}\n\n{ratings_table([rating for rating in own if rating.position == position], full_names)}'
        for position, title in LINES)
    return f'''Scale: {one(AVERAGE)} — average Premier League regular in this position, 7.1 or more — strong, 7.7 or more — among the best. Method — in [rating rules](docs/rules/ratings.md).

## Strength by position

Minutes-weighted average for each position group this season.

{lines_table(ratings, club)}

## Player ratings

“Previous seasons” — weighted average of the displayed seasons, favouring recent years. “Rating” shrinks towards 6.5 for players with fewer minutes. Dash — played less than one-fifth of the league season minutes. “Last {RECENT}” — Premier League matches, excluded from the forecast. Position according to Fantasy, while [absences](team:{club.slug}/squad) use the latest match, so positions may differ.

{sections}

Unrated, no Premier League minutes since {season_name(PAST_SEASONS[0])}: {', '.join(unrated) or 'none'}.

## Chance creators

Highest xG+xA per 90 minutes: {', '.join(f'{full_names.get(player.player_id, player.name)} {number(player.creation)}' for player in creators)}. When a regular starter on this list is missing, the forecast [reduces expected goals](docs/rules/forecast.md#lineup).
'''
