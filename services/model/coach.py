"""Profile of a coach: python3 -m services.model.coach <team> [--check], or --find <part of a club name>."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import mean, pstdev
import json
import sys

from services.match_data.analysis import record
from services.match_data.clubs import club_name, find_club
from services.match_data.coaches import current_coach, find_teams, league_jobs, spell_matches
from services.match_data.markdown import MISSING, now, number, table
from services.match_data.matches import SEASONS, league_history
from services.match_data.robots import link_errors
from services.match_data.source import ROOT, SourceError
from services.model.formations import expected_history

LEAST_SURPLUS = 4
SPELL_FIELDS = ('club', 'from', 'role', 'formation', 'summary', 'url')


class CoachError(ValueError):
    """The agent's file cannot be used, the message lists what to fix."""


@dataclass
class Spell:
    """One job of the coach. The source formation comes from an article, the matches from the data."""
    club: str
    team_id: str
    start: date
    end: date
    role: str
    formation: str
    summary: str
    url: str
    matches: list
    has_exact_dates: bool = True


@dataclass
class Profile:
    coach: object
    spells: list
    data: dict
    stranger: str

    @property
    def matches(self):
        return sorted((one for spell in self.spells for one in spell.matches), key=lambda one: one.match.kickoff)

    @property
    def played_since(self):
        """Count matches the text may not know yet. One on the day of the description counts: silence would hide it."""
        return sum(one.match.kickoff.date().isoformat() >= self.data['updated'] for one in self.current) if self.data else 0

    @property
    def current(self):
        return self.spells[-1].matches if self.spells and self.spells[-1].end is None else []


def parse_day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def spell_errors(index, item, today):
    title = f'spell {index}'
    if not isinstance(item, dict):
        return [f'{title}: must be an object']
    missing = [name for name in SPELL_FIELDS if not item.get(name)]
    if missing:
        return [f'{title}: missing fields {", ".join(missing)}']
    start, end = parse_day(item['from']), parse_day(item['to']) if item.get('to') else None
    errors = link_errors(title, item['url'])
    if start is None or item.get('to') and end is None:
        errors.append(f'{title}: dates must be YYYY-MM-DD')
    elif end and end < start:
        errors.append(f'{title}: end before start')
    elif max(start, end or start) > today:
        errors.append(f'{title}: date in the future')
    if item.get('team_id') is not None and not (isinstance(item['team_id'], str) and item['team_id'].isdigit()):
        errors.append(f'{title}: team_id — digit string or null')
    return errors


def problems(data, today=None, team_id=None):
    """List everything wrong with the agent's file."""
    if not isinstance(data, dict):
        return ['file must contain an object JSON']
    errors, updated, today = [], parse_day(data.get('updated')), today or now().date()
    if updated is None:
        errors.append('updated: date must be YYYY-MM-DD')
    elif updated > today:
        errors.append('updated: date in the future')
    if not isinstance(data.get('coach'), str) or not data['coach'].strip():
        errors.append('coach: missing coach name')
    if not isinstance(data.get('coach_id'), str) or not data['coach_id'].isdigit():
        errors.append('coach_id: digit string, shown by services.model.coach')
    career = data.get('career')
    if not isinstance(career, list) or not career:
        return errors + ['career: must be a nonempty list']
    found = [error for index, item in enumerate(career, 1) for error in spell_errors(index, item, today)]
    if not found:
        starts = [item['from'] for item in career]
        if starts != sorted(starts):
            found.append('career: spells must run from oldest to newest')
        if [bool(item.get('to')) for item in career] != [True] * (len(career) - 1) + [False]:
            found.append('career: only the last spell may lack an end date, current spell')
        if any(later['from'] < (earlier.get('to') or '') for earlier, later in zip(career, career[1:])):
            found.append('career: spells must not overlap')
        if team_id and career[-1].get('team_id') != team_id:
            found.append(f'career: last spell — current club, its team_id {team_id}')
    style = data.get('style')
    if not isinstance(style, list) or not style:
        found.append('style: must be a nonempty list')
    else:
        found += [error for index, item in enumerate(style, 1) for error in (
            link_errors(f'style {index}', item.get('url')) if isinstance(item, dict) and item.get('text')
            else [f'style {index}: requires text and url'])]
    return errors + found + ([] if data.get('conclusion') else ['conclusion: missing conclusion'])


def coach_file(club):
    return ROOT / 'docs' / 'teams' / club.slug / 'coach.json'


def load(club, folder=None):
    """Return the agent's file, None when the coach was not described yet."""
    file = Path(folder) / 'coach.json' if folder else coach_file(club)
    if not file.exists():
        return None
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except ValueError as error:
        raise CoachError(f'{club.name}: coach.json unreadable: {error}')
    found = problems(data, team_id=club.id)
    if found:
        raise CoachError(f'{club.name}: correct coach.json:\n- ' + '\n- '.join(found))
    return data


def known_career(club, coach):
    """Build Premier League jobs from team sheets, for a coach the agent has not described.

    The source has no days of appointment and leaving for past jobs, so they last from the first match to the last one.
    """
    past = sorted((min(days).isoformat(), max(days).isoformat(), club_name(team_id, name), team_id)
                  for team_id, (name, days) in league_jobs(coach).items())
    return [{'club': name, 'team_id': team_id, 'from': start, 'to': end, 'role': 'head coach', 'formation': '', 'summary': '', 'url': ''}
            for start, end, name, team_id in past + [(coach.joined, None, club.name, club.id)]]


def profile(club, data=None):
    """Collect the career of the present coach, None when the club has none."""
    coach = current_coach(club)
    if coach is None:
        return None
    stranger = '' if data is None or data['coach_id'] == coach.id else data['coach']
    data = None if stranger else data
    spells, seen = [], set()
    for item in data['career'] if data else known_career(club, coach):
        start, end = parse_day(item['from']), parse_day(item.get('to'))
        matches = spell_matches(coach.id, item['team_id'], start, end, has_exact_dates=bool(data)) if item.get('team_id') else []
        spells.append(Spell(item['club'], item.get('team_id') or '', start, end, item['role'], item['formation'], item['summary'],
                            item['url'], [one for one in matches if one.match.id not in seen], bool(data) or end is None))
        seen |= {one.match.id for one in matches}
    return Profile(coach, spells, data, stranger)


def formation_groups(matches, of_rival=False):
    """Return [(formation, matches)] from the most used one. Matches without a formation are left out."""
    named = [(one.rival_formation if of_rival else one.formation, one) for one in matches]
    counts = Counter(formation for formation, _ in named if formation)
    return [(formation, [one for name, one in named if name == formation]) for formation, _ in counts.most_common()]


def results(matches):
    """Sum matches of the coach, each from the side of the club he had then."""
    totals = [record([one.match], one.team_id) for one in matches]
    total = record([], '')
    for one in totals:
        for name in ('played', 'won', 'drawn', 'lost', 'scored', 'conceded', 'clean_sheets'):
            setattr(total, name, getattr(total, name) + getattr(one, name))
    return total


def surplus(matches):
    """Return goal differences beyond the strength of the club in league matches the model has judged."""
    expected = expected_history(league_history(), SEASONS[1:])
    found = []
    for one in matches:
        if one.match.is_league and one.match.id in expected:
            home, away = expected[one.match.id]
            extra = one.match.home_goals - one.match.away_goals - (home - away)
            found.append(extra if one.match.side(one.team_id) == 'home' else -extra)
    return found


def usual_spread():
    """Return how much one league match usually strays from the expected goal difference."""
    expected = expected_history(league_history(), SEASONS[1:])
    return pstdev(match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
                  for match in league_history() if match.finished and match.id in expected)


def surplus_text(values, spread):
    """Give the average with its error. A few alike results must not look exact, so the usual spread is the least."""
    if len(values) < LEAST_SURPLUS:
        return MISSING
    average = round(mean(values), 2) + 0.0
    sign = '+' if average > 0 else ''
    return f'{sign}{number(average)} ± {number(max(pstdev(values), spread) / len(values) ** 0.5)}'


def against(matches, team_id):
    """Return matches of the coach against the club, the newest first."""
    return [one for one in reversed(matches) if one.match.opponent_id(one.team_id) == team_id]


def signals_text(club, found):
    """Tell the agent who the coach is and which clubs of his career the source covers."""
    lines = [f'{club.name}. Coach — {found.coach.name}, coach_id {found.coach.id}, at the club since {found.coach.joined}, born {found.coach.born}.']
    if found.stranger:
        lines.append(f'coach.json describes another coach, {found.stranger}. Rewrite the profile.')
    rows = [(spell.club, spell.team_id or MISSING, spell.start, spell.end or 'present', len(spell.matches),
             ', '.join(f'{formation} — {len(matches)}' for formation, matches in formation_groups(spell.matches)) or MISSING)
            for spell in found.spells]
    dated = sum(one.is_dated for one in found.matches)
    if dated:
        lines.append(f'Matches, attributed using dates alone, because the source did not name the coach: {dated}.')
    return '\n\n'.join(lines + [table(['Club', 'team_id', 'From', 'To', 'Matches on record', 'Formations on record'], rows)])


def main(arguments):
    if arguments[:1] == ['--find'] and len(arguments) == 2:
        found = find_teams(arguments[1])
        return print('\n'.join(f'{team_id} — {name}' for team_id, name in found.items()) or 'No data for this club, use team_id null')
    names = [argument for argument in arguments if not argument.startswith('--')]
    if len(names) != 1:
        raise SystemExit('Example: python3 -m services.model.coach manchester-city, with --check after saving the file, or --find Salzburg')
    club = find_club(names[0])
    data = load(club)
    if '--check' in arguments and data is None:
        raise SystemExit(f'{club.name}: none {coach_file(club).relative_to(ROOT)}')
    found = profile(club, data)
    if found is None:
        raise SystemExit(f'{club.name}: source does not list a current coach')
    print(signals_text(club, found))
    if '--check' in arguments:
        if found.stranger:
            raise SystemExit(1)
        print(f'\ncoach.json valid, career spells {len(found.spells)}')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
    except CoachError as error:
        raise SystemExit(str(error))
