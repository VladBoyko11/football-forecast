"""Big chances, shots from the box, active and passive games, goals by period, saves and shot quality: chances.md."""
from collections import Counter
from datetime import datetime, timezone

from services.match_data.analysis import record
from services.match_data.markdown import MISSING, day, number, percent, table
from services.match_data.matches import CURRENT_SEASON, season_name, team_matches
from services.match_data.squads import raw_events
from services.model.activity import ACTIVITIES, BOTH, CONTROL, FEW_CHANCES, LEAST_OF_EACH, LEAST_TOGETHER, activity_norms, behaviour
from services.model.events import SIDES, load_games

LAST = 5
CREATED = (('Possession', 'possession', 0), ('Big chances', 'big_chances', 1), ('Shots from the box', 'box_shots', 1),
           ('Entries into the box', 'box_entries', 1))
PERIODS = ('1–15', '16–30', '31–45+', '46–60', '61–75', '76–90+')
PERIOD_LENGTH, HALF, FULL = 15, 45, 90
HALF_TIME = ('ahead', 'level', 'behind')


def season_games(club_id, games):
    """Return the club's league games of this season with the side it played on, the oldest first."""
    return [(game, int(game.away_id == club_id)) for game in games if game.season == CURRENT_SEASON and club_id in (game.home_id, game.away_id)]


def groups(played):
    return {'Season': played, 'Home': [item for item in played if item[1] == 0], 'Away': [item for item in played if item[1] == 1],
            f'Last {LAST}': played[-LAST:]}


def averages(played, key):
    """Return the average of the team and of its opponents over games where both are known."""
    pairs = [(counts[side], counts[1 - side]) for game, side in played if (counts := game.counts(key))]
    return tuple(sum(pair[index] for pair in pairs) / len(pairs) for index in (0, 1)) if pairs else (None, None)


def pair_of(values, digits=1):
    return MISSING if None in values else ' : '.join(number(value, digits) for value in values)


def created_table(parts):
    """Compare what the team creates with what it allows. Parts are {title: games with the side}."""
    return table(['Matches', 'Played', *(title for title, _, _ in CREATED)],
                 [(name, len(played), *(pair_of(averages(played, key), digits) for _, key, digits in CREATED)) for name, played in parts.items()])


def activity_cells(played):
    """Count active, mixed and passive games, and who had the ball in the passive ones."""
    found = [(known, SIDES[side]) for game, side in played if (known := behaviour(game))]
    counts = Counter(known.activity for known, _ in found)
    with_ball = sum(known.activity == 'passive' and known.attacking_side == side for known, side in found)
    return (len(found), *(f'{counts[name]} ({percent(counts[name] / len(found))})' if found else MISSING for name in ACTIVITIES),
            with_ball, counts['passive'] - with_ball)


def activity_table(parts, games):
    """Show how often each kind of game happened, with the league norm in the last row."""
    norms = activity_norms(games)
    rows = [(name, *activity_cells(played)) for name, played in parts.items()]
    rows.append(('League norm', sum(norm.matches for norm in norms.values()), *(percent(norms[name].share) for name in ACTIVITIES), MISSING, MISSING))
    return table(['Matches', 'Played', 'Active', 'Mixed', 'Passive', 'Passive, this team had the ball', 'Passive, this team defended'], rows)


def norms_table(games):
    return table(['Kind of game', 'Matches', 'Share', 'Goals per match', 'Over 2.5'],
                 [(name, norm.matches, percent(norm.share), number(norm.goals), MISSING if norm.over is None else percent(norm.over))
                  for name, norm in activity_norms(games).items()])


def activity_rule():
    return (f'Active — both teams had at least {LEAST_OF_EACH} big chances and at least {LEAST_TOGETHER} together. Passive — one team had at least {CONTROL}% '
            f'of the ball and neither had more than {FEW_CHANCES} big chances. Everything else is mixed.')


def period_of(goal):
    """Return the index of the 15 minutes the goal fell in. Stoppage time belongs to the end of its half."""
    minute = int(goal['time'])
    if goal.get('period') == 'FirstHalf':
        minute = min(minute, HALF)
    elif goal.get('period') == 'SecondHalf':
        minute = max(minute, HALF + 1)
    return (min(minute, FULL) - 1) // PERIOD_LENGTH


def goals_by_period(matches, team_id):
    """Return goals scored and conceded in every 15 minutes, and how many matches have the minutes of all goals."""
    scored, conceded, known = Counter(), Counter(), 0
    for match in matches:
        events = raw_events(match.id)
        sides = {side: (events.get(f'{side}Team') or {}).get('goals') or [] for side in SIDES}
        if not events or (len(sides['home']), len(sides['away'])) != (match.home_goals, match.away_goals):
            continue
        known += 1
        own = match.side(team_id)
        for side, goals in sides.items():
            (scored if side == own else conceded).update(map(period_of, goals))
    return scored, conceded, known


def periods_table(matches, team_id):
    scored, conceded, _ = goals_by_period(matches, team_id)
    return table(['Minutes', 'Scored', 'Conceded'], [(name, scored[index], conceded[index]) for index, name in enumerate(PERIODS)])


def half_time_table(matches, team_id):
    """Show how games ended after the team was ahead, level or behind at half-time."""
    parts = {name: [] for name in HALF_TIME}
    for match in matches:
        if match.half_time:
            own, rival = match.half_time if match.home_id == team_id else match.half_time[::-1]
            parts[HALF_TIME[0 if own > rival else 1 if own == rival else 2]].append(match)
    rows = []
    for name, part in parts.items():
        total = record(part, team_id)
        rows.append((name, total.played, f'{total.won}-{total.drawn}-{total.lost}', number(total.points_per_match if part else None)))
    return table(['At half-time', 'Matches', 'Final W-D-L', 'Points per match'], rows)


def quality_table(played):
    """Compare shots on target with their quality and with goals, for the team and against it."""
    rows = []
    for name, own in (('This team', True), ('Opponents', False)):
        index = 0 if own else 1
        shots, xg, on_target = (averages(played, key)[index] for key in ('shots_on_target', 'xg', 'xg_on_target'))
        saves = averages(played, 'saves')[1 - index]
        goals = [game.home_goals if (side == 0) == own else game.away_goals for game, side in played]
        rows.append((name, number(shots, 1), number(xg), number(on_target), number(sum(goals) / len(goals) if goals else None), number(saves, 1),
                     percent(saves / shots) if saves is not None and shots else MISSING))
    return table(['Shots of', 'On target per match', 'xG per match', 'xG on target per match', 'Goals per match', 'Saved per match', 'Share saved'], rows)


def kind_text(known, own, names):
    """Name the kind of a game and, when one team attacked, which one."""
    if known is None:
        return MISSING
    return known.activity if known.attacking_side in (None, BOTH) else f'{known.activity}, {names[known.attacking_side != own]} had the ball'


def counts_pair(game, side, key):
    values = game.counts(key)
    digits = 1 if key == 'possession' else 0
    return MISSING if values is None else f'{values[side]:.{digits}f} : {values[1 - side]:.{digits}f}'


def matches_table(played, matches, club):
    by_id, rows = {match.id: match for match in matches}, []
    for game, side in played[::-1]:
        match = by_id[game.id]
        half = MISSING if not match.half_time else '%d:%d' % match.half_time
        rows.append((day(match.kickoff), match.venue(club.id), match.opponent(club.id), f'{match.home_goals}:{match.away_goals}', half,
                     *(counts_pair(game, side, key) for key in ('possession', 'big_chances', 'box_shots', 'box_entries', 'saves')),
                     kind_text(behaviour(game), SIDES[side], (club.name, match.opponent(club.id)))))
    return table(['Date', 'Venue', 'Opponent', 'Score', 'Half-time', 'Possession', 'Big chances', 'Box shots', 'Box entries', 'Saves', 'Kind of game'], rows)


def render(club, moment=None):
    games = load_games(moment or datetime.now(timezone.utc))
    played = season_games(club.id, games)
    known = {game.id for game, _ in played}
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.id in known]
    parts = groups(played)
    timed = goals_by_period(matches, club.id)[2]
    return f'''Premier League matches this season {season_name(CURRENT_SEASON)}. A pair is this team : its opponents. How to use it before a match — in [match character](docs/rules/character.md#active-or-passive).

## Chances created and allowed

Averages per match.

{created_table(parts)}

## Active and passive games

{activity_rule()} The norm covers all matches since {season_name(games[0].season) if games else season_name(CURRENT_SEASON)}.

{activity_table(parts, games)}

### What each kind brings

{norms_table(games)}

## Goals by period

Matches with the minutes of all goals — {timed} of {len(matches)}. Stoppage time belongs to the end of its half.

{periods_table(matches, club.id)}

## Results by half-time score

{half_time_table(matches, club.id)}

## Shot quality and saves

xG on target counts only shots on target and where they went. More goals than that may mean weak goalkeeping, fewer may mean good saves, and both may be luck. Goals include own goals, which are not shots on target.

{quality_table(played)}

## Matches of the season

Score and half-time — home : away. Other columns list this team first.

{matches_table(played, matches, club)}
'''
