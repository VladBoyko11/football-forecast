"""Cards or corners of both teams before one Premier League match, for the card and the corner analyst.

python3 -m services.forecast.counts cards <home> <away> [--fixture-id ID] [--referee "Name"]
python3 -m services.forecast.counts corners <home> <away> [--fixture-id ID]
It reads saved responses and never goes online.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import datetime, timezone
from operator import itemgetter
import re

from services.forecast.local import upcoming
from services.match_data.clubs import find_club
from services.match_data.derbies import derby_name
from services.match_data.markdown import MISSING, day, day_and_time, number, percent, table
from services.match_data.matches import CURRENT_SEASON, SEASONS, league_history, referee, season_name, season_stats, team_matches
from services.match_data.restarts import match_counts
from services.match_data.source import SourceError
from services.match_data.squads import DUTIES, availability, near_ban, takers, team_lineups
from services.model.events import chance_more, chance_over, expectations, load_games
from services.model.markets import COUNT_MARKETS, TITLES, title
from services.teams.__main__ import data_line
from services.teams.events import counted, known, pair_text

LAST = 10
LINES = 5
SMALL_SAMPLE = 5
LAST_STARTS = 5
CORNERS = tuple(DUTIES)[1]
VENUES = ('home', 'away')


@dataclass(frozen=True)
class Kind:
    """What one analyst looks at: the counted columns, the metric of the model and the market of the winner."""
    columns: tuple
    metric: str
    winner_market: str


KINDS = {
    'cards': Kind((('Yellow cards', 'yellow_events'), ('Card points', 'card_points')), 'card_points', 'cards_1x2'),
    'corners': Kind((('Corners taken', 'corners_taken'),), 'corners_taken', 'corners_1x2'),
}


def league_counts(club, before):
    """Return finished Premier League matches of the club with the counts of both teams, the oldest first."""
    return [counted(match, club.id) for season in SEASONS for match in team_matches(club.id, season)
            if match.is_league and match.finished and match.kickoff < before]


def at_venue(matches, club, venue):
    return [item for item in matches if item['match'].venue(club.id) == venue]


def samples(matches, club, venue):
    """Yield the groups to compare: overall and at the venue of the coming match, this season and lately."""
    for name, group in (('all venues', matches), (venue, at_venue(matches, club, venue))):
        yield f'Season {season_name(CURRENT_SEASON)}, {name}', [item for item in group if item['match'].season == CURRENT_SEASON]
        yield f'Last {LAST}, {name}', group[-LAST:]


def average_cells(group, key):
    """Return averages for, against and together, with the number of matches where both teams are known."""
    pairs = known(group, key)
    if not pairs:
        return (*[MISSING] * 3, 0)
    own, rival = (sum(pair[side] for pair in pairs) / len(pairs) for side in (0, 1))
    sample = f'{len(pairs)}, small sample' if len(pairs) < SMALL_SAMPLE else len(pairs)
    return number(own), number(rival), number(own + rival), sample


def averages_table(kind, matches, club, venue):
    rows = [(group_name, column, *average_cells(group, key)) for group_name, group in samples(matches, club, venue)
            for column, key in kind.columns]
    return table(['Matches', 'Count', 'For', 'Against', 'Both', 'Sample'], rows)


def recent_table(kind, matches, club):
    rows = [(day(item['match'].kickoff), item['match'].venue(club.id), item['match'].opponent(club.id),
             '{}:{}'.format(*item['match'].goals(club.id)), *(pair_text(item, key) for _, key in kind.columns),
             referee(item['match'].id) or MISSING) for item in matches[-LAST:][::-1]]
    return table(['Date', 'Venue', 'Opponent', 'Score', *(column for column, _ in kind.columns), 'Referee'], rows)


def match_totals(matches, key):
    """Return totals of both teams in the matches where the source knows both."""
    pairs = [[counts[key] for counts in match_counts(match).values()] for match in matches]
    return [sum(pair) for pair in pairs if pair and None not in pair]


def referee_table(kind, name, before):
    """Compare the referee's matches with all the others of the same seasons."""
    judged = [match for match in league_history() if match.finished and match.kickoff < before and referee(match.id)]
    rows = []
    for period, matches in ((f'Season {season_name(CURRENT_SEASON)}', [match for match in judged if match.season == CURRENT_SEASON]),
                            (f'Since {season_name(judged[0].season)}' if judged else 'On record', judged)):
        own = [match for match in matches if referee(match.id) == name]
        for column, key in kind.columns:
            mine, league = match_totals(own, key), match_totals(matches, key)
            rows.append((period, column, len(mine), number(sum(mine) / len(mine) if mine else None),
                         number(sum(league) / len(league) if league else None)))
    return table(['Period', 'Count', 'Matches', 'Per match with this referee', 'League per match'], rows)


def referee_text(kind, name, expected, before):
    if name is None:
        return 'Not named in the saved data. Check the appointment, then add `--referee "Name"`.'
    factor = f' The model multiplies the expected count by {number(expected.referee_factor)}.' if expected else ''
    return f'{name}.{factor}\n\n{referee_table(kind, name, before)}'


def fouls_table(clubs):
    """Show who fouls and who gets fouled, per match from the season totals of the source."""
    rows = []
    for club in clubs:
        totals = season_stats(club.id, CURRENT_SEASON)
        played = totals.get('gamesPlayed')
        fouls = (totals.get(key) if played else None for key in ('totalFoulsConceded', 'totalFoulsWon'))
        rows.append((club.name, int(played) if played else MISSING, *(number(None if count is None else count / played, 1) for count in fouls)))
    return table(['Team', 'Matches', 'Fouls committed per match', 'Fouls won per match'], rows)


def recent_starts(club, before):
    """Return a function that says in how many of the last league line-ups a player started."""
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.is_league and match.finished and match.kickoff < before]
    lineups = team_lineups(matches[-LAST_STARTS:], club.id)
    return lambda player_id: f'{sum(any(starter.player_id == player_id for starter in lineup.starters) for lineup in lineups)}/{len(lineups)}'


def league_cards(status):
    """Return the bookings the league counts towards the ban. The number in the player's profile may differ from it."""
    found = re.search(r'has (\d+) Premier League yellow', status.ban_risk)
    return int(found[1]) if found else status.yellow_cards


def ban_length(status):
    found = re.search(r'(\d+)-match', status.ban_risk)
    return f'{found[1]}-match ban' if found else 'a ban'


def suspension_table(clubs, before):
    """Show whose next booking brings a ban, by the count of the league."""
    rows = []
    for club in clubs:
        starts = recent_starts(club, before)
        rows += [(club.name, status.name, league_cards(status), status.label, starts(status.player_id), ban_length(status))
                 for status in near_ban(availability(club.id))]
    return table(['Team', 'Player', 'League yellow cards', 'Status', f'Starts in last {LAST_STARTS}', 'Next booking brings'], rows) if rows \
        else 'Nobody in either team is one booking away from a ban.'


def takers_table(clubs, before):
    """Show who takes corners in each team, the first choice first, and whether each of them is available."""
    rows = []
    for club in clubs:
        starts = recent_starts(club, before)
        rows += [(club.name, order, status.name, status.label, starts(status.player_id))
                 for order, status in enumerate(takers(availability(club.id), CORNERS), 1)]
    return table(['Team', 'Order', 'Player', 'Status', f'Starts in last {LAST_STARTS}'], rows) if rows else 'The source names no takers.'


def derby_text(clubs):
    name = derby_name(*clubs)
    return f'{name}.' if name else 'Not in the list of rivalries kept in the project.'


def expected_table(expected, clubs):
    names = (*(club.name for club in clubs), 'Match')
    return table(['Side', 'Expected', 'League norm', 'Difference'],
                 [(name, number(expected.mean(side)), number(expected.league_mean(side)),
                   f'{expected.mean(side) - expected.league_mean(side):+.2f}') for name, side in zip(names, (*VENUES, 'total'))])


def usual_lines(expected, side):
    """Return five half lines around the league average, where a bookmaker offers prices."""
    first = max(0.5, int(expected.league_mean(side)) + 0.5 - LINES // 2)
    return [first + step for step in range(LINES)]


def fair_price(chance):
    return f'{1 / chance:.2f}' if chance > 0.01 else MISSING


def counted_for(side, venue):
    """Return how to read a pair (for, against) of the club playing at the venue: a total, its own count or its opponents' one."""
    return sum if side == 'total' else itemgetter(0 if side == venue else 1)


def landed(matches, key, count, line):
    """Say how often the count was over the line in the last matches, by those with data."""
    pairs = known(matches[-LAST:], key)
    return f'{sum(count(pair) > line for pair in pairs)} of {len(pairs)}' if pairs else MISSING


def lines_table(kind, expected, clubs, played):
    """Give each half line one row: chances, fair prices and how often over landed lately in the matches of both teams."""
    names, rows = dict(zip(VENUES, (club.name for club in clubs))), []
    groups = [(venue, group) for club, venue, matches in zip(clubs, VENUES, played) for group in (matches, at_venue(matches, club, venue))]
    for market, (metric, side) in COUNT_MARKETS.items():
        for line in usual_lines(expected, side) if metric == kind.metric else ():
            over, league = (chance_over(average, expected.scatter(side), line) for average in (expected.mean(side), expected.league_mean(side)))
            name = TITLES[market].format(**names)
            rows.append((f'{name[0].upper()}{name[1:]}', line, percent(over), percent(1 - over), percent(league), fair_price(over), fair_price(1 - over),
                         *(landed(group, kind.metric, counted_for(side, venue), line) for venue, group in groups)))
    lately = (f'{names[venue]}, last {LAST}{place}' for venue in VENUES for place in ('', f' {venue}'))
    return table(['Count', 'Line', 'Over', 'Under', 'League norm, over', 'Fair price, over', 'Fair price, under', *lately], rows)


def winner_table(kind, expected, clubs):
    """Give the chances of having more than the opponent."""
    names, here, league = [club.name for club in clubs], chance_more(expected), chance_more(expected.league())
    return table(['Selection', 'This match', 'League norm', 'Fair price'],
                 [(title(kind.winner_market, selection, None, *names), percent(here[selection]), percent(league[selection]), fair_price(here[selection]))
                  for selection in here])


def report(kind_name, fixture, clubs, appointed, now):
    """Write everything the analyst needs about the counts of one match."""
    kind = KINDS[kind_name]
    expected = expectations(load_games(now), now, *(club.id for club in clubs), appointed).get(kind.metric)
    played = [league_counts(club, now) for club in clubs]
    parts = [f'# {clubs[0].name} – {clubs[1].name}: {kind_name}', data_line(*clubs),
             f'Fixture {fixture.id}, {day_and_time(fixture.kickoff)} Kyiv. Premier League matches only, cups are on the `events` page of each team. '
             f'“For” is the team, “against” its opponent. {MISSING} means no data.']
    if kind_name == 'cards':
        parts += ['Card points follow BetKing: a yellow is one, a red is two, a second yellow makes three in total.',
                  '## Referee', referee_text(kind, appointed, expected, now), '## Fouls', fouls_table(clubs),
                  '## Derby', derby_text(clubs), '## Risk of suspension', suspension_table(clubs, now)]
    else:
        parts += ['## Corner takers', takers_table(clubs, now)]
    for club, venue, matches in zip(clubs, VENUES, played):
        parts += [f'## {club.name}, {venue}', averages_table(kind, matches, club, venue), f'### {club.name}, last {LAST} matches',
                  'Counts and score — this team first.', recent_table(kind, matches, club)]
    if expected is None:
        return '\n\n'.join([*parts, '## Expected counts', 'Too few earlier matches with data for an estimate.'])
    return '\n\n'.join([
        *parts, '## Expected counts', "From the tested model, before the match analyst's call.", expected_table(expected, clubs),
        '## Chances by line', 'The fair price has no margin. Compare chances, not prices: a better price is no reason to reject.\n\n'
        f'The last four columns say how often over landed in the last {LAST} matches of each team, counting those with data. Under landed in the rest. '
        "A line of one team takes that team's own count and what the opponents of the other team had, the total takes both teams together.",
        lines_table(kind, expected, clubs, played), f'### Most {kind_name}', winner_table(kind, expected, clubs)])


def main(arguments=None):
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('kind', choices=tuple(KINDS))
    parser.add_argument('home')
    parser.add_argument('away')
    parser.add_argument('--fixture-id')
    parser.add_argument('--referee', help='Appointed referee, when the saved data does not name one yet')
    options = parser.parse_args(arguments)
    clubs, now = (find_club(options.home), find_club(options.away)), datetime.now(timezone.utc)
    fixture = upcoming(clubs, now, options.fixture_id)
    print(report(options.kind, fixture, clubs, options.referee or referee(fixture.id), now))


if __name__ == '__main__':
    try:
        main()
    except (SourceError, ValueError) as error:
        raise SystemExit(str(error))
