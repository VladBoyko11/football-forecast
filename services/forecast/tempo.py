"""Compare both teams’ Premier League results by tempo, activity, formation and starters before a fixture."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone

from services.forecast.local import upcoming
from services.forecast.prediction import lineup_key, view_teams
from services.match_data.analysis import record, result_letter
from services.match_data.clubs import find_club
from services.match_data.markdown import MISSING, day, number, table
from services.match_data.matches import CURRENT_SEASON, standing
from services.match_data.positions import lineup_roles, role_starts
from services.match_data.source import SourceError
from services.model.character import TEMPOS, real_tempo
from services.model.activity import behaviour
from services.model.events import SIDES, load_games
from services.teams.chances import activity_rule, activity_table, counts_pair, created_table, kind_text, norms_table

SMALL_SAMPLE = 3
UPPER_HALF = 10


@dataclass(frozen=True)
class Evidence:
    match: object
    lineup: object
    game: object
    tempo: str
    index: float
    place: int
    shared: int
    same_role: int


def chosen_roles(lineup):
    """Respect gaps in a projection and avoid assigning roles to an unordered official list."""
    if lineup.places:
        return {place.player.player_id: place.role for place in lineup.places if place.player}
    return lineup_roles(lineup) if lineup.has_rows else {}


def evidence(team, games):
    """Pair each completed league match with its own lineup and statistics by match ID."""
    club_id = team.club.id
    by_id = {game.id: game for game in games}
    selected = {player.player_id for player in team.lineup.starters}
    roles = chosen_roles(team.lineup)
    found = []
    for match, lineup in zip(team.finished, team.lineups):
        if not match.is_league or match.season != CURRENT_SEASON:
            continue
        game = by_id.get(match.id)
        index, tempo = (real_tempo(game, games) if game else None) or (None, MISSING)
        place = (standing(match.opponent_id(club_id), CURRENT_SEASON) or {}).get('overall', {}).get('position')
        ids = {player.player_id for player in lineup.starters}
        shared = len(selected & ids) if len(ids) == len(selected) == 11 else None
        past = lineup_roles(lineup)
        same_role = sum(past.get(key) == role for key, role in roles.items()) if past and roles else None
        found.append(Evidence(match, lineup, game, tempo, index, place, shared, same_role))
    return found


def results(club_id, matches):
    total = record([item.match for item in matches], club_id)
    sample = 'no data' if not matches else 'small sample' if total.played < SMALL_SAMPLE else ''
    return (total.played, f'{total.won}-{total.drawn}-{total.lost}', f'{total.scored}:{total.conceded}',
            number(total.points_per_match if matches else None), sample)


def comparison(team, venue, matches):
    """Compare the same groups at the fixture venue and across the season."""
    groups = defaultdict(list)
    for item in matches:
        groups['All', 'All'].append(item)
        groups[item.tempo, 'All'].append(item)
        groups['All', item.lineup.formation or MISSING].append(item)
        groups[item.tempo, item.lineup.formation or MISSING].append(item)
    formations = sorted({item.lineup.formation or MISSING for item in matches})
    proposed = team.lineup.formation
    if proposed and proposed not in formations:
        formations.append(proposed)
    tempos = list(TEMPOS) + ([MISSING] if any(item.tempo == MISSING for item in matches) else [])
    pairs = [('All', 'All')] + [(tempo, 'All') for tempo in tempos] + [('All', shape) for shape in formations]
    pairs += [(tempo, shape) for shape in formations for tempo in tempos if groups[tempo, shape]]
    club_id = team.club.id
    rows = []
    for pair in pairs:
        both = groups[pair]
        here = [item for item in both if item.match.venue(club_id) == venue]
        rows.append((*pair, *results(club_id, here), *results(club_id, both)))
    columns = ('Played', 'W-D-L', 'Goals', 'Points per match', 'Sample')
    return table(['Tempo', 'Formation', *(f'{scope} {column}' for scope in (venue, 'season') for column in columns)], rows)


def player_fit(team):
    lineup = team.lineup
    roles = chosen_roles(lineup)
    history = role_starts(team.league_lineups)
    rows = []
    for player in lineup.starters:
        role = roles.get(player.player_id)
        counts = history.get(player.player_id)
        common = counts.most_common(1)[0][0] if counts else MISSING
        rows.append((player.name, role or MISSING, common, counts[role] if counts and role else MISSING,
                     sum(counts.values()) if counts else MISSING))
    for place in lineup.places:
        if not place.player:
            rows.append(('Unfilled', place.role, MISSING, MISSING, MISSING))
    return table(['Starter', 'Role', 'Most frequent role', 'Starts in role', 'Starts with known roles'], rows)


def activity_groups(club_id, venue, matches):
    """Group games with statistics by venue and by the half of the table the opponent is in now."""
    found = [(item, (item.game, int(item.match.away_id == club_id))) for item in matches if item.game]
    here = [(item, pair) for item, pair in found if item.match.venue(club_id) == venue]
    parts = {'Season': found, venue.capitalize(): here}
    for name, group in tuple(parts.items()):
        parts[f'{name}, opponents in places 1–{UPPER_HALF}'] = [(item, pair) for item, pair in group if item.place and item.place <= UPPER_HALF]
        parts[f'{name}, opponents below place {UPPER_HALF}'] = [(item, pair) for item, pair in group if item.place and item.place > UPPER_HALF]
    return {name: [pair for _, pair in group] for name, group in parts.items()}


def match_rows(club, matches):
    club_id = club.id
    for item in sorted(matches, key=lambda item: (item.place or 99, item.match.kickoff)):
        match, side = item.match, int(item.match.away_id == club_id)
        tempo = f'{number(item.index)} {item.tempo}' if item.index is not None else MISSING
        pairs = [counts_pair(item.game, side, key) if item.game else MISSING for key in ('possession', 'big_chances', 'box_shots', 'box_entries')]
        kind = kind_text(behaviour(item.game), SIDES[side], (club.name, match.opponent(club_id))) if item.game else MISSING
        yield (item.place or MISSING, match.opponent(club_id), day(match.kickoff), match.venue(club_id),
               result_letter(match, club_id), '%d:%d' % match.goals(club_id), tempo, *pairs, kind,
               item.lineup.formation or MISSING, item.shared if item.shared is not None else MISSING,
               item.same_role if item.same_role is not None else MISSING)


def report(fixture, teams, games):
    parts = [f'Fixture {fixture.id}. Lineup key: {lineup_key(fixture, teams)}',
             'Premier League this season. Scores and results are from each team’s perspective. '
             'Tempo 1.00 is the league norm for shots and touches in the box. '
             f'Fewer than {SMALL_SAMPLE} matches is a small sample. {MISSING} means missing data.',
             '## Active or passive', activity_rule(), norms_table(games)]
    for team, venue in zip(teams, ('home', 'away')):
        lineup = team.lineup
        kind = 'Official' if lineup.is_official else 'Expected'
        shape = lineup.formation or MISSING
        if not lineup.is_formation_known:
            shape += ' (formation pending, last league formation used for the forecast)'
        matches = evidence(team, games)
        behaviours = activity_groups(team.club.id, venue, matches)
        parts.extend([f'## {team.club.name}, {venue}', f'{kind} lineup, {shape}, {len(lineup.starters)} starters.',
                      f'### {team.club.name}: who attacked and who defended', 'A pair is this team : its opponents, per match.',
                      created_table(behaviours), activity_table(behaviours, games),
                      f'### {team.club.name}: starters and tempo', player_fit(team), comparison(team, venue, matches),
                      table(['Place', 'Opponent', 'Date', 'Venue', 'Result', 'Score', 'Tempo', 'Possession', 'Big chances', 'Box shots', 'Box entries',
                             'Kind of game', 'Formation', 'Shared starters', 'Same role'], match_rows(team.club, matches))])
    return '\n\n'.join(parts)


def main(arguments):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('home')
    parser.add_argument('away')
    parser.add_argument('--fixture-id')
    parser.add_argument('--without', action='append', default=[], metavar='PLAYER')
    options = parser.parse_args(arguments)
    clubs = find_club(options.home), find_club(options.away)
    cutoff = datetime.now(timezone.utc)
    fixture = upcoming(clubs, cutoff, options.fixture_id)
    teams = view_teams(fixture, *clubs, options.without, include_stats=False)
    print(report(fixture, teams, load_games(cutoff)))


if __name__ == '__main__':
    try:
        main(None)
    except (SourceError, ValueError) as error:
        raise SystemExit(str(error))
