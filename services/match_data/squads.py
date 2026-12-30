"""Line-ups, minutes and availability of players, read from saved responses."""
from dataclasses import dataclass, field
from typing import Optional

from services.match_data.memory import remembered
from services.match_data.snapshots import cached, fantasy_url, match_resources, saved
from services.match_data.stored import part

FULL_TIME = 90
POSITIONS = {'Goalkeeper': 'GK', 'Defender': 'DF', 'Midfielder': 'MF', 'Forward': 'FW'}
UNAVAILABLE = {'i': 'injured', 's': 'suspended', 'u': 'left the club', 'n': 'unavailable'}
DOUBTFUL = 'd'
LIKELY_CHANCE = 50
BAN_RISK = 'suspension_risk'
DUTIES = {'Penalties': 'penalties_order', 'Corners and indirect free kicks': 'corners_and_indirect_freekicks_order',
          'Direct free kicks': 'direct_freekicks_order'}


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
class Sheet:
    """What a team sheet says about the team: the head coach, the formation and its rows of player ids."""
    coach_id: str
    coach: str
    formation: str
    rows: list


NO_SHEET = Sheet('', '', '', [])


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
    joined: str = ''
    ban_risk: str = ''
    duties: tuple = ()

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


def head_of(team):
    """Return (coach id, coach name) from a raw team sheet, empty strings when it names no head coach."""
    head = next((raw for raw in team.get('managers') or [] if raw.get('type') == 'Manager'), {})
    return head.get('id', ''), player_name(head) if head else ''


def raw_sheets(match_id):
    """Return {side: raw team sheet}, without the sides the source has not published."""
    known = part(match_id, 'lineups') or cached(match_resources(match_id)[1]) or {}
    return {side: known[f'{side}_team'] for side in ('home', 'away') if known.get(f'{side}_team')}


def raw_events(match_id):
    """Return {'homeTeam', 'awayTeam': goals, cards and substitutions}, empty without data."""
    return part(match_id, 'events') or cached(match_resources(match_id)[2]) or {}


@remembered
def match_sheets(match_id):
    """Return {side: Sheet} of a match, an empty sheet for a side without data."""
    known, found = raw_sheets(match_id), {}
    for side in ('home', 'away'):
        raw = known.get(side)
        formation = (raw or {}).get('formation') or {}
        found[side] = Sheet(*head_of(raw), formation.get('formation', ''), formation.get('lineup') or []) if raw else NO_SHEET
    return found


@remembered
def match_lineups(match_id):
    """Return {side: line-up}. Without saved events a starter counts as playing the whole match."""
    known = raw_sheets(match_id)
    events = raw_events(match_id) if known else {}
    return {side: parse_lineup(raw, events.get(f'{side}Team') or {}) for side, raw in known.items()}


def match_lineup(match, team_id):
    """Return the line-up of the team, empty until the source publishes it."""
    return match_lineups(match.id).get(match.side(team_id)) or Lineup('', '')


def team_lineups(matches, team_id):
    return [match_lineup(match, team_id) for match in matches]


def all_match_rows(matches):
    """Return [(formation, rows of player ids) of the home and the away team] for each match, empty without data."""
    return [[(sheet.formation, sheet.rows) for sheet in match_sheets(match.id).values()] for match in matches]


def all_match_formations(matches):
    return [tuple(formation for formation, _ in sides) for sides in all_match_rows(matches)]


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
        joined=raw.get('team_join_date') or '',
        ban_risk=next((risk.get('notes') or 'one booking from a ban' for risk in raw.get('scout_risks') or [] if risk.get('property') == BAN_RISK), ''),
        duties=tuple((duty, raw[key]) for duty, key in DUTIES.items() if raw.get(key)),
    )


@remembered
def fantasy_players():
    """Return everyone in the Fantasy list with the field names of the source."""
    return saved(fantasy_url())['elements']


def availability(team_id):
    """Return {player id: Availability} for everyone Fantasy lists under the club."""
    return {str(raw['code']): parse_availability(raw) for raw in fantasy_players() if str(raw['team_code']) == team_id}


def takers(statuses, duty):
    """Return those who take the set piece in the order of the club, without players who left."""
    found = [(order, status) for status in statuses.values() if not status.has_left for name, order in status.duties if name == duty]
    return [status for _, status in sorted(found, key=lambda pair: (pair[0], pair[1].name))]


def near_ban(statuses):
    """Return players one booking away from a suspension by the source's own count."""
    return sorted((status for status in statuses.values() if status.ban_risk and not status.has_left), key=lambda status: status.name)


def departed(team_id):
    """Return ids of players who left the club or play for another club of the league."""
    return {str(raw['code']) for raw in fantasy_players() if raw['status'] == 'u' or str(raw['team_code']) != team_id}
