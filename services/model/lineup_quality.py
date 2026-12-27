"""Main line-up, key players and the quality of a published line-up.

python3 -m services.model.lineup_quality <home> <away> judges the next match of the pair.
With --last, one team or a pair, it judges the latest finished match instead.
"""
from collections import Counter
from dataclasses import dataclass
from statistics import mean
import sys

from services.match_data.analysis import player_seasons
from services.match_data.clubs import find_club
from services.match_data.markdown import MISSING, day_and_time, number, percent, table
from services.match_data.matches import CURRENT_SEASON, team_matches, upcoming
from services.match_data.positions import (
    FAMILIAR, NEAR, POSITION_VALUES, STRANGE, UNKNOWN, best_places, familiar_roles, formation_roles, lineup_roles,
    position_status, role_history, role_starts)
from services.match_data.source import SourceError
from services.match_data.squads import availability, departed, match_lineup, team_lineups
from services.model.ratings import league_ratings

WEIGHTS = {'mainness': 0.50, 'keys': 0.30, 'positions': 0.20}
LABELS = ((8.0, 'first choice'), (6.5, 'near first choice'), (5.0, 'mixed'))
LOWEST_LABEL = 'reserve'
REGULAR_SHARE, TOP_RATED, TOP_CREATORS, TOP_MINUTES = 0.6, 5, 3, 3
KEY_REASONS = 2
KEY_MINUTES_SHARE, MATCH_MINUTES = 0.25, 90
FAMILIAR_ROLE_BONUS = 1000
LEAST_MATCHES = 5


@dataclass(frozen=True)
class Slot:
    """One place of the main line-up and who takes it most often."""
    role: str
    player_id: str
    name: str
    role_starts: int
    starts: int
    appearances: int
    minutes: int
    backup: str


@dataclass(frozen=True)
class KeyPlayer:
    player_id: str
    name: str
    starts: int
    reasons: tuple


@dataclass(frozen=True)
class Starter:
    player_id: str
    name: str
    role: str
    starts: int
    position: str
    usual_roles: str
    main_role: str
    is_key: bool


@dataclass(frozen=True)
class Absent:
    """A main or key player who does not start."""
    name: str
    role: str
    starts: int
    is_key: bool
    reason: str


@dataclass
class Season:
    """The team before the match that is being judged."""
    club: object
    matches: list
    lineups: list
    gone: set
    statuses: dict

    @property
    def played(self):
        return len(self.matches)


@dataclass
class Quality:
    score: float
    label: str
    parts: dict
    starters: list
    absent: list
    replaced: list
    formation: str


def main_formation(lineups):
    """Return the most used formation the project understands, empty when there is none."""
    known = Counter(lineup.formation for lineup in lineups if formation_roles(lineup.formation))
    return known.most_common(1)[0][0] if known else ''


def main_lineup(lineups, gone=()):
    """Fill the most used formation with the most frequent starters, each in a role he is used to this season."""
    order, seasons = formation_roles(main_formation(lineups)), player_seasons(lineups)
    counts = {player: roles for player, roles in role_starts(lineups).items() if player not in gone}

    def value(player, role):
        count = counts[player][role]
        if not count:
            return None
        season = seasons[player]
        bonus = FAMILIAR_ROLE_BONUS if role in familiar_roles(counts[player]) else 0
        return bonus + season.starts * 10 + count + season.minutes / 1e5

    places = best_places({player: [value(player, role) for role in order] for player in sorted(counts)}, len(order))
    slots, main = [], set(places.values())
    for place, role in enumerate(order):
        if place not in places:
            continue
        player, same = places[place], [other for other in places if other < place and order[other] == role]
        backups = sorted((other for other in counts if counts[other][role] and other not in main),
                         key=lambda other: (-counts[other][role], -seasons[other].minutes))
        backup = f'{seasons[backups[len(same)]].name}, {counts[backups[len(same)]][role]}' if len(backups) > len(same) else MISSING
        season = seasons[player]
        slots.append(Slot(role, player, season.name, counts[player][role], season.starts, season.appearances, season.minutes, backup))
    return slots


def key_players(lineups, ratings, gone=()):
    """Name players with at least two reasons to be called key. The ratings are of this team only.

    Whoever hardly played is left out: the team has managed without him, and his rating rests on too little.
    """
    least = KEY_MINUTES_SHARE * MATCH_MINUTES * len(lineups)
    seasons = {player: season for player, season in player_seasons(lineups).items() if player not in gone and season.minutes >= least}
    rated = [rating for rating in ratings if rating.player_id in seasons and rating.minutes]
    best = {rating.player_id for rating in sorted(rated, key=lambda rating: -rating.estimate)[:TOP_RATED]}
    creators = {rating.player_id for rating in sorted(rated, key=lambda rating: -rating.creation)[:TOP_CREATORS]}
    used = {player for player, _ in sorted(seasons.items(), key=lambda item: -item[1].minutes)[:TOP_MINUTES]}
    estimates = {rating.player_id: rating for rating in rated}
    found = []
    for player, season in seasons.items():
        share = season.starts / len(lineups)
        reasons = [text for is_true, text in (
            (share >= REGULAR_SHARE, f'starts {percent(share)} matches'),
            (player in best, f'rating {number(estimates[player].estimate, 1)}, team top five' if player in best else ''),
            (player in creators, f'creates {number(estimates[player].creation)} xG+xA per match' if player in creators else ''),
            (player in used, 'top three by minutes'),
        ) if is_true]
        if len(reasons) >= KEY_REASONS:
            found.append(KeyPlayer(player, season.name, season.starts, tuple(reasons)))
    return sorted(found, key=lambda key: (-len(key.reasons), -key.starts))


def absence_reason(player_id, lineup, statuses):
    """Name an injury, a ban or a doubt even for a player on the bench, where it explains the coach's choice."""
    place = 'on the bench' if player_id in lineup.bench else 'out of the squad'
    status = statuses.get(player_id)
    return f'{place}, {status.label}' if status and (status.is_out or status.is_doubtful) else place


def label(score):
    return next((name for limit, name in LABELS if round(score, 1) >= limit), LOWEST_LABEL)


def mainness(starters, slots):
    """Average two shares: starts of the eleven against the main one, and main players among them.

    The first alone hardly notices rotation in a team where the reserves start a lot too.
    """
    main = {slot.player_id for slot in slots}
    by_starts = min(1.0, sum(starter.starts for starter in starters) / sum(slot.starts for slot in slots))
    return (by_starts + sum(starter.player_id in main for starter in starters) / len(slots)) / 2


def replacements(slots, starters, roles):
    """Pair every main player who does not start with whoever takes his role today, None when the role is gone."""
    started, main = {starter.player_id for starter in starters}, {slot.player_id for slot in slots}
    newcomers = [starter for starter in starters if starter.player_id not in main or
                 next(slot.role for slot in slots if slot.player_id == starter.player_id) != starter.role]
    found = []
    for slot in (slot for slot in slots if slot.player_id not in started and roles):
        taker = next((starter for starter in newcomers if starter.role == slot.role), None)
        if taker:
            newcomers.remove(taker)
        found.append((slot, taker))
    return found


def judge(lineup, season, ratings, history):
    """Score a published line-up from 0 to 10 against the season before it, None without a known main line-up."""
    slots, keys = main_lineup(season.lineups, season.gone), key_players(season.lineups, ratings, season.gone)
    if not slots:
        return None
    seasons, main = player_seasons(season.lineups), {slot.player_id: slot for slot in slots}
    key_ids, roles = {key.player_id for key in keys}, lineup_roles(lineup)
    starters = []
    for player in lineup.starters:
        role, starts = roles.get(player.player_id), history.get(player.player_id, Counter())
        starters.append(Starter(
            player.player_id, player.name, role or MISSING,
            seasons[player.player_id].starts if player.player_id in seasons else 0,
            position_status(role, starts) if role else MISSING,
            ', '.join(f'{usual} {starts[usual]}' for usual in familiar_roles(starts)) if starts else MISSING,
            main[player.player_id].role if player.player_id in main else '', player.player_id in key_ids))
    parts = {'mainness': mainness(starters, slots)}
    known = [POSITION_VALUES[starter.position] for starter in starters if starter.position in POSITION_VALUES]
    if known:
        parts['positions'] = mean(known)
    importance = {key.player_id: len(key.reasons) for key in keys}
    started = {starter.player_id for starter in starters}
    if importance:
        parts['keys'] = sum(value for player, value in importance.items() if player in started) / sum(importance.values())
    score = 10 * sum(WEIGHTS[name] * value for name, value in parts.items()) / sum(WEIGHTS[name] for name in parts)
    names = {**{slot.player_id: (slot.name, slot.role, slot.starts) for slot in slots},
             **{key.player_id: (key.name, main[key.player_id].role if key.player_id in main else MISSING, key.starts) for key in keys}}
    absent = [Absent(name, role, starts, player in key_ids, absence_reason(player, lineup, season.statuses))
              for player, (name, role, starts) in names.items() if player not in started]
    return Quality(score, label(score), parts, starters, sorted(absent, key=lambda one: (-one.is_key, -one.starts)),
                   replacements(slots, starters, roles), lineup.formation)


def season_before(club, moment, is_finished=False):
    """Collect the season up to the moment. Past injuries are unknown, so a finished match gets none."""
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished and match.kickoff < moment]
    return Season(club, matches, team_lineups(matches, club.id), departed(club.id), {} if is_finished else availability(club.id))


def judge_team(lineup, season, ratings, history=None):
    """Judge one side, None when there is too little of the season to compare with."""
    if season.played < LEAST_MATCHES:
        return None
    own = [rating for rating in ratings if rating.team_id == season.club.id]
    return judge(lineup, season, own, history or role_history(season.matches, season.lineups))


def part_text(parts):
    titles = {'mainness': 'regulars', 'keys': 'key players', 'positions': 'positions'}
    known = [f'{titles[name]} {percent(parts[name])}' for name in WEIGHTS if name in parts]
    return ', '.join(known + [f'{titles[name]} not assessed' for name in WEIGHTS if name not in parts])


def places_text(quality):
    """Name everyone outside his own role, and say when the roles could not be checked."""
    if not lineup_is_mapped(quality):
        return ('positions not assessed, formation pending' if not quality.formation
                else f'positions not assessed, formation {quality.formation} unrecognized')
    lines = [f'{starter.name} — {starter.role}, {starter.position}, normally: {starter.usual_roles}'
             for starter in quality.starters if starter.position in (FAMILIAR, NEAR, STRANGE)]
    unknown = [starter.name for starter in quality.starters if starter.position == UNKNOWN]
    if unknown:
        lines.append(f'insufficient data for {", ".join(unknown)}')
    return '; '.join(lines) or 'all in position'


def lineup_is_mapped(quality):
    return any(starter.position != MISSING for starter in quality.starters)


def replaced_text(quality):
    return '; '.join(f'{slot.role}: {taker.name} instead of {slot.name}' if taker else
                     f'{slot.role}: this formation has no such role, usually there {slot.name}' for slot, taker in quality.replaced) or MISSING


def main_text(starter):
    if not starter.main_role:
        return 'no'
    return 'yes' if starter.role in (starter.main_role, MISSING) else f'yes, but usually {starter.main_role}'


def quality_text(season, quality):
    """Write the judgement of one team as Markdown."""
    if quality is None:
        return f'{season.club.name}: matches this season — {season.played}, regular lineup not yet identifiable, no basis for comparison.'
    rows = [(f'{starter.name}{" ★" if starter.is_key else ""}', starter.role, f'{starter.starts}/{season.played}',
             main_text(starter), starter.position, starter.usual_roles) for starter in quality.starters]
    absent = '; '.join(f'{one.name}{" ★" if one.is_key else ""} ({one.starts}/{season.played}, {one.reason})' for one in quality.absent)
    return f'''**{season.club.name}: {number(quality.score, 1)} of 10, lineup {quality.label}.** {part_text(quality.parts).capitalize()}.

- Missing regulars and key players: {absent or 'all present'}.
- Replacing regulars: {replaced_text(quality)}.
- Outside primary position: {places_text(quality)}.

{table(['Starter', 'Role today', 'Season starts', 'Regular', 'Position', 'Usual roles, starts over three seasons'], rows)}

★ — key player.'''


def fixture_text(home, away):
    """Judge both published line-ups of the next match of the pair."""
    fixture = next((match for match in upcoming(team_matches(home.id, CURRENT_SEASON)) if match.away_id == away.id
                    and match.home_id == home.id), None)
    if fixture is None:
        raise SystemExit(f'No upcoming match {home.name} – {away.name}. For a completed match add --last')
    lines, ratings = [f'{home.name} – {away.name}, {day_and_time(fixture.kickoff)} Kyiv time.'], None
    for club in (home, away):
        lineup = match_lineup(fixture, club.id)
        if not lineup.is_published:
            lines.append(f'{club.name}: lineup not yet published, assessment pending. Usually announced 75 minutes before kickoff.')
            continue
        season, ratings = season_before(club, fixture.kickoff), ratings or league_ratings()
        lines.append(quality_text(season, judge_team(lineup, season, ratings)))
    return '\n\n'.join(lines)


def last_match(clubs):
    """Return the latest finished match of one team or of a pair."""
    ids = {club.id for club in clubs}
    found = [match for match in team_matches(clubs[0].id, CURRENT_SEASON)
             if match.finished and ids <= {match.home_id, match.away_id}]
    if not found:
        raise SystemExit(f'No match played this season: {" – ".join(club.name for club in clubs)}')
    return found[-1]


def last_match_text(clubs):
    """Judge the line-ups of a finished match by the season before it. The result is left out on purpose."""
    match, ratings = last_match(clubs), league_ratings()
    lines = [f'{match.home} – {match.away}, {day_and_time(match.kickoff)} Kyiv time. Only starts before this match are counted. '
             'Ratings, key players and formation — use current data, the source does not archive match-day injuries.']
    for club in clubs:
        season = season_before(club, match.kickoff, is_finished=True)
        history = role_history(season.matches, season.lineups, before=match.kickoff)
        lines.append(quality_text(season, judge_team(match_lineup(match, club.id), season, ratings, history)))
    return '\n\n'.join(lines)


def main(arguments):
    clubs = [find_club(argument) for argument in arguments if not argument.startswith('--')]
    if '--last' in arguments and len(clubs) in (1, 2):
        return print(last_match_text(clubs))
    if len(clubs) != 2:
        raise SystemExit('Example: python3 -m services.model.lineup_quality newcastle-united manchester-city, for a completed match add --last')
    print(fixture_text(*clubs))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable, lineup not assessed: {error}')
