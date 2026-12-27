"""Line-ups, minutes and availability of players."""
from dataclasses import dataclass, field
from typing import Optional

from services.match_data.matches import match_settled
from services.match_data.source import FANTASY, HOUR, PREMIER_LEAGUE, fetch, fetch_many

FULL_TIME = 90
LIVE = 60
POSITIONS = {'Goalkeeper': 'GK', 'Defender': 'DF', 'Midfielder': 'MF', 'Forward': 'FW'}
UNAVAILABLE = {'i': 'injured', 's': 'suspended', 'u': 'left the club', 'n': 'unavailable'}
DOUBTFUL = 'd'
LIKELY_CHANCE = 50


@dataclass
class Appearance:
    player_id: str
    name: str
    position: str
    started: bool
    minutes: int
    goals: int = 0
    assists: int = 0


@dataclass
class Lineup:
    """One team in one match. Starters keep the order of the formation, goalkeeper first.

    Substitutes are those who came on, the bench is everyone named without starting.
    """
    formation: str
    manager: str
    starters: list = field(default_factory=list)
    substitutes: list = field(default_factory=list)
    bench: set = field(default_factory=set)

    @property
    def is_published(self):
        return len(self.starters) == 11


@dataclass(frozen=True)
class Availability:
    """Fantasy Premier League record of a player."""
    player_id: str
    name: str
    position: str
    status: str
    news: str
    news_date: str
    chance: Optional[int]
    form: float
    minutes: int
    goals: int
    assists: int
    expected_goals: float
    expected_assists: float
    yellow_cards: int

    @property
    def has_left(self):
        return self.status == 'u'

    @property
    def is_out(self):
        """True when the player should not be expected in the line-up."""
        if self.status in UNAVAILABLE:
            return True
        return self.status == DOUBTFUL and (self.chance or 0) < LIKELY_CHANCE

    @property
    def is_doubtful(self):
        return self.status == DOUBTFUL

    @property
    def label(self):
        if self.is_doubtful:
            return f'doubtful, {self.chance or 0}%'
        return UNAVAILABLE.get(self.status, 'available')


def line_positions(lines):
    """Derive positions from the rows of a formation, for starters the source leaves unlabelled."""
    names = ['GK', 'DF'] + ['MF'] * (len(lines) - 3) + ['FW']
    return {player: name for name, line in zip(names, lines) for player in line} if len(lines) > 3 else {}


def player_name(raw):
    return raw.get('knownName') or f"{raw.get('firstName', '')} {raw.get('lastName', '')}".strip()


def minute(event):
    """Return the minute of an event, stoppage time counted as the end of the match."""
    return min(int(event['time']), FULL_TIME)


def played_minutes(player_id, started, side):
    """Return minutes on the pitch from substitutions and red cards of the side."""
    entered = 0 if started else None
    left = FULL_TIME
    for change in side.get('subs', []):
        if change.get('playerOnId') == player_id:
            entered = minute(change)
        if change.get('playerOffId') == player_id:
            left = minute(change)
    for card in side.get('cards', []):
        if card.get('playerId') == player_id and card['type'] != 'Yellow':
            left = min(left, minute(card))
    return 0 if entered is None else max(left - entered, 1)


def came_on(player_id, side):
    return any(change.get('playerOnId') == player_id for change in side.get('subs', []))


def parse_lineup(team, side):
    """Join a line-up with the events of the same team.

    Starters are announced some minutes before the formation, then the formation stays empty. The Conference League
    never gets one: there everyone who is not a substitute starts, and the order is not the order of a formation.
    """
    players = {raw['id']: raw for raw in team.get('players', [])}
    formation = team.get('formation') or {}
    lines = formation.get('lineup', [])
    announced = [player for player, raw in players.items() if raw.get('position') != 'Substitute']
    announced = announced if len(announced) == 11 else []
    order, by_line = [player for line in lines for player in line] or announced, line_positions(lines)
    managers = team.get('managers') or []
    lineup = Lineup(formation.get('formation', ''), player_name(managers[0]) if managers else '', bench=set(players) - set(order))
    goals = [goal for goal in side.get('goals', []) if goal.get('goalType') != 'Own']
    for player_id in order + [other for other in players if other not in order]:
        raw = players.get(player_id)
        started = player_id in order
        if raw is None or not (started or came_on(player_id, side)):
            continue
        position = raw['position'] if raw['position'] in POSITIONS else raw.get('subPosition', '')
        appearance = Appearance(
            player_id=player_id,
            name=player_name(raw),
            position=POSITIONS.get(position) or by_line.get(player_id, '—'),
            started=started,
            minutes=played_minutes(player_id, started, side),
            goals=sum(goal.get('playerId') == player_id for goal in goals),
            assists=sum(goal.get('assistPlayerId') == player_id for goal in goals),
        )
        (lineup.starters if started else lineup.substitutes).append(appearance)
    return lineup


def match_lineup(match, team_id):
    """Return the line-up of the team, empty until the source publishes it."""
    age = {'max_age': HOUR if match.finished else LIVE, 'settled': match_settled(match)}
    teams = fetch(f'{PREMIER_LEAGUE}/v3/matches/{match.id}/lineups', **age)
    side = {}
    if match.finished:
        events = fetch(f'{PREMIER_LEAGUE}/v1/matches/{match.id}/events', **age)
        side = events['homeTeam' if match.side(team_id) == 'home' else 'awayTeam']
    return parse_lineup(teams[f'{match.side(team_id)}_team'], side)


def starting_lineup(match, team_id):
    """Return the line-up without substitutions and goals, which need another request for each match."""
    teams = fetch(f'{PREMIER_LEAGUE}/v3/matches/{match.id}/lineups', settled=match_settled(match))
    return parse_lineup(teams[f'{match.side(team_id)}_team'], {})


def match_rows(match):
    """Return (formation, rows of player ids) of the home and the away team, empty when the source has none."""
    teams = fetch(f'{PREMIER_LEAGUE}/v3/matches/{match.id}/lineups', settled=match_settled(match))
    shapes = [teams[f'{side}_team'].get('formation') or {} for side in ('home', 'away')]
    return [(shape.get('formation') or '', shape.get('lineup') or []) for shape in shapes]


def match_formations(match):
    return tuple(formation for formation, _ in match_rows(match))


def team_lineups(matches, team_id):
    return fetch_many(lambda match: match_lineup(match, team_id), matches)


def parse_availability(raw):
    return Availability(
        player_id=str(raw['code']),
        name=raw['web_name'],
        position={1: 'GK', 2: 'DF', 3: 'MF', 4: 'FW'}.get(raw['element_type'], '—'),
        status=raw['status'],
        news=raw['news'],
        news_date=(raw['news_added'] or '')[:10],
        chance=raw['chance_of_playing_next_round'],
        form=float(raw['form']),
        minutes=raw['minutes'],
        goals=raw['goals_scored'],
        assists=raw['assists'],
        expected_goals=float(raw['expected_goals']),
        expected_assists=float(raw['expected_assists']),
        yellow_cards=raw['yellow_cards'],
    )


def fantasy_players():
    return fetch(f'{FANTASY}/bootstrap-static/', HOUR)['elements']


def availability(team_id):
    """Return {player id: Availability} for everyone Fantasy lists under the club."""
    return {str(raw['code']): parse_availability(raw) for raw in fantasy_players() if str(raw['team_code']) == team_id}


def departed(team_id):
    """Return ids of players who left the club or play for another club of the league."""
    return {str(raw['code']) for raw in fantasy_players() if raw['status'] == 'u' or str(raw['team_code']) != team_id}
