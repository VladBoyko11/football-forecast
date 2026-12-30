"""Write facts of finished matches and completed seasons to docs/seasons/<season>.json, one line per match.

python3 -m services.match_data.facts [<team> …]   what is stored, and the last matches of the teams
A refresh calls store() itself. Only responses downloaded after a match or a season settled are used, so a stored fact is final.
"""
from datetime import datetime, timezone
import json
import sys

from services.context.files import write
from services.match_data.clubs import CLUBS, find_club
from services.match_data.history import FANTASY_POSITIONS, season_line
from services.match_data.markdown import day, table
from services.match_data.matches import (
    CURRENT_SEASON, SEASONS, in_order, league_matches, match_settled, referee_in, season_name, season_settled, table_rows, team_matches)
from services.match_data.memory import forget
from services.match_data.restarts import settled_counts
from services.match_data.snapshots import archive_url, final, match_resources, standings_url, totals_url
from services.match_data.source import SourceError
from services.match_data.stored import STATS, season_facts, season_file, stored_matches

TOTALS = ('gamesPlayed', 'expectedGoals', 'goals', 'goalsConceded', 'totalShots', 'blockedShots', 'possessionPercentage', 'cleanSheets',
          'totalFoulsConceded', 'totalFoulsWon')
PLAYER = ('id', 'knownName', 'firstName', 'lastName', 'position', 'subPosition')
MANAGER = ('id', 'type', 'knownName', 'firstName', 'lastName')
EVENTS = {'goals': ('time', 'period', 'playerId', 'assistPlayerId', 'goalType'), 'cards': ('time', 'playerId', 'type'),
          'subs': ('time', 'playerOnId', 'playerOffId')}
LAST_SHOWN = 3


def only(raw, fields):
    return {name: raw[name] for name in fields if name in raw}


def stats_part(match):
    rows = final(match_resources(match.id)[0], match_settled(match))
    return None if rows is None else {str(row['teamId']): only(row['stats'], STATS) for row in rows}


def sheet_facts(team):
    formation = team.get('formation') or {}
    return {'formation': only(formation, ('formation', 'lineup')), 'managers': [only(raw, MANAGER) for raw in team.get('managers') or []],
            'players': [only(raw, PLAYER) for raw in team.get('players', [])]}


def lineups_part(match):
    sheets = final(match_resources(match.id)[1], match_settled(match))
    return None if sheets is None else {side: sheet_facts(team) for side, team in sheets.items() if side in ('home_team', 'away_team') and team}


def events_part(match):
    sides = final(match_resources(match.id)[2], match_settled(match))
    return None if sides is None else {
        side: {kind: [only(event, fields) for event in sides[side].get(kind) or []] for kind, fields in EVENTS.items() if kind in sides[side]}
        for side in ('homeTeam', 'awayTeam') if sides.get(side)}


def referee_part(match):
    officials = final(match_resources(match.id)[3], match_settled(match))
    return None if officials is None else referee_in(officials) or ''


PARTS = {'referee': referee_part, 'stats': stats_part, 'counts': settled_counts, 'lineups': lineups_part, 'events': events_part}


def match_facts(match, known):
    """Describe a match. Parts stored before stay as they are, the others are taken from final responses."""
    parts = {name: known[name] if known.get(name) is not None else build(match) for name, build in PARTS.items()}
    return {'id': match.id, 'kickoff': match.kickoff.isoformat(), 'competition': match.competition, 'stage': match.stage, 'ground': match.ground,
            'home': match.home, 'away': match.away, 'home_id': match.home_id, 'away_id': match.away_id, 'score': [match.home_goals, match.away_goals],
            'half_time': match.half_time and list(match.half_time), 'penalties': match.penalties, **parts}


def whole_table(season):
    """Return the stored table, None when it lacks a club of the league and must be looked up again."""
    table = season_facts(season).get('table') or {}
    return table if table and {match.home_id for match in league_matches(season)} <= set(table) else None


def whole_totals(season):
    """Return the stored totals of the clubs that have every number."""
    return {team_id: line for team_id, line in (season_facts(season).get('totals') or {}).items() if set(TOTALS) <= set(line)}


def season_summary(season, now):
    """Return the final table, totals of the clubs and lines of the players, only for a season that is over."""
    moment = season_settled(season)
    if now < moment:
        return {}
    known, found = season_facts(season), {}
    for name, whole, url, read in (('table', whole_table(season), standings_url(season), table_rows),
                                   ('players', known.get('players'), archive_url(season, 'players_raw'), player_rows)):
        found[name] = whole or ((response := final(url, moment)) and read(response)) or known.get(name)
    totals, whole = dict(known.get('totals') or {}), whole_totals(season)
    for team_id in found['table'] or ():
        response = whole.get(team_id) or final(totals_url(team_id, season), moment)
        if response:
            totals[team_id] = only(response.get('stats', response), TOTALS)
    return {**found, 'totals': totals}


def player_rows(rows):
    """Return {player id: [position, minutes, points, expected goals and assists]} of everyone with a position."""
    lines = {str(raw['code']): season_line(raw) for raw in rows}
    return {player: [line.position, line.minutes, line.points, line.creation] for player, line in lines.items()
            if line.position in FANTASY_POSITIONS.values()}


def settled_matches(season, now):
    """Return finished matches of the league and of its present clubs that no longer change."""
    found = {match.id: match for club in CLUBS for match in team_matches(club.id, season)}
    found.update((match.id, match) for match in league_matches(season))
    return in_order(match for match in found.values() if match.finished and now >= match_settled(match))


def encoded(season, summary, matches):
    """Return JSON with one match per line, so that a new match is one new line."""
    head = {'season': season, 'statistics': list(STATS), **summary}
    lines = [f'{json.dumps(name)}: {json.dumps(value, ensure_ascii=False)}' for name, value in head.items()]
    rows = ',\n'.join(json.dumps(match, ensure_ascii=False) for match in matches)
    return '{\n' + ',\n'.join(lines) + ',\n"matches": [\n' + rows + '\n]\n}\n'


def store(now=None):
    """Add every new final fact to the season files. Return how many matches each season has."""
    now, sizes = now or datetime.now(timezone.utc), {}
    for season in SEASONS:
        known = {match['id']: match for match in season_facts(season).get('matches', ())}
        matches = [match_facts(match, known.get(match.id, {})) for match in settled_matches(season, now)]
        text, file = encoded(season, season_summary(season, now), matches), season_file(season)
        if matches and not (file.is_file() and file.read_text(encoding='utf-8') == text):
            write(file, text)
        sizes[season] = len(matches)
    forget()
    return sizes


def has_details(match):
    """Tell whether everything about a match is stored, so that there is nothing to download."""
    found = stored_matches().get(match.id, {})
    return all(found.get(name) is not None for name in ('referee', 'stats', 'lineups', 'events'))


def state_of(match, now):
    if has_details(match):
        return 'stored'
    return 'waits until the source stops correcting it' if now < match_settled(match) else 'not stored, run --refresh'


def overview(clubs, now):
    rows = [(season_name(season), len(played), sum(map(has_details, played)), sum(now < match_settled(match) for match in played))
            for season in SEASONS for played in [[match for match in league_matches(season) if match.finished]]]
    parts = [table(['Season', 'Finished league matches', 'Stored', 'Too recent'], rows)]
    for club in clubs:
        last = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished][-LAST_SHOWN:]
        parts.append(f'## {club.name}\n\n' + table(['Date', 'Competition', 'Match', 'Facts'], [
            (day(match.kickoff), match.competition, f'{match.home} {match.home_goals}:{match.away_goals} {match.away}', state_of(match, now)) for match in last]))
    return '\n\n'.join(parts)


if __name__ == '__main__':
    try:
        print(overview([find_club(slug) for slug in sys.argv[1:]], datetime.now(timezone.utc)))
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
