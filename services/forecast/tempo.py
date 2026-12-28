"""Show how this season's league matches of two teams really went: python3 -m services.forecast.tempo <home> <away>."""
from contextlib import closing
from datetime import datetime, timezone
import sys

from services.database import connect
from services.match_data.clubs import club_name, find_club
from services.match_data.markdown import MISSING, day, number, table
from services.match_data.matches import CURRENT_SEASON, standing
from services.match_data.source import SourceError
from services.model.character import real_tempo
from services.model.events import load_games


def rows(club, venue, games):
    """Yield the team's matches at the venue, the strongest opponents first."""
    side = 0 if venue == 'home' else 1
    found = []
    for game in games:
        if game.season != CURRENT_SEASON or (game.home_id, game.away_id)[side] != club.id:
            continue
        rival = (game.home_id, game.away_id)[1 - side]
        place = (standing(rival, CURRENT_SEASON) or {}).get('overall', {}).get('position')
        tempo, possession = real_tempo(game, games), game.sides[side].get('possession')
        found.append((place or 99, club_name(rival, rival), day(game.kickoff), f'{game.home_goals}:{game.away_goals}',
                      f'{number(tempo[0])} {tempo[1]}' if tempo else MISSING, MISSING if possession is None else f'{possession:.0f}%'))
    return sorted(found)


def report(home, away, games):
    parts = []
    for club, venue in ((home, 'home'), (away, 'away')):
        parts.append(f'## {club.name}, {venue}\n\n' + table(['Place', 'Opponent', 'Date', 'Score', 'Tempo', f'{club.name} possession'],
                                                             rows(club, venue, games)))
    return ('Tempo 1.00 is an average Premier League match by shots and touches in the box. Score — home : away.\n\n' + '\n\n'.join(parts))


def main(arguments):
    if len(arguments) != 2:
        raise SystemExit(__doc__)
    home, away = map(find_club, arguments)
    with closing(connect()) as db:
        games = load_games(db, datetime.now(timezone.utc))
    print(report(home, away, games))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except (SourceError, ValueError) as error:
        raise SystemExit(str(error))
