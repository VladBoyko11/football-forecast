"""Meetings with every club of the league, looked up at the last refresh: head-to-head.md."""
from services.match_data.analysis import VENUE_NAMES, record, result_letter
from services.match_data.clubs import CLUBS
from services.match_data.markdown import MISSING, day, number, score, table
from services.match_data.matches import season_name
from services.match_data.meetings import MEETING_SEASONS, finished_matches, meetings


def anchor(name):
    return name.lower().replace(' ', '-')


def results(total):
    return f'{total.won}-{total.drawn}-{total.lost}' if total.played else MISSING


def at_venue(matches, team_id, venue):
    return record([match for match in matches if match.venue(team_id) == venue], team_id)


def summary_row(club, rival, matches):
    total, last = record(matches, club.id), matches[0]
    return (f'[{rival.name}](#{anchor(rival.name)})', total.played, results(total), f'{total.scored}:{total.conceded}',
            number((total.scored + total.conceded) / total.played, 1), results(at_venue(matches, club.id, 'home')),
            results(at_venue(matches, club.id, 'away')), f'{day(last.kickoff)}, {result_letter(last, club.id)}')


def matches_table(club, matches):
    return table(['Date', 'Competition', 'Venue', 'Home', 'Score', 'Away', 'Outcome'],
                 [(day(match.kickoff), match.competition, VENUE_NAMES[match.venue(club.id)], match.home, score(match),
                   match.away, result_letter(match, club.id)) for match in matches])


def render(club):
    played = finished_matches(club.id)
    pairs = [(rival, meetings(played, rival.id)) for rival in CLUBS if rival.id != club.id]
    known = [(rival, matches) for rival, matches in pairs if matches]
    absent = ', '.join(rival.name for rival, matches in pairs if not matches)
    summary = table(['Opponent', 'Matches', 'W-D-L', 'Goals', 'Goals per match', 'Home', 'Away', 'Last meeting'],
                    [summary_row(club, rival, matches) for rival, matches in known])
    sections = '\n\n'.join(f'### {rival.name}\n\n{matches_table(club, matches)}' for rival, matches in known)
    note = f'\n\nNo recorded meetings with these clubs: {absent}.' if absent else ''
    return f'''Looked up from the source at the last refresh, not stored in the project. Available official games since {season_name(played[0].season if played else MEETING_SEASONS[0])} against current Premier League clubs. W-D-L and goals — from this team's perspective. Neutral finals and semi-finals are excluded from “home” and “away”. [Source gaps](docs/rules/sources.md#gaps) affect the Championship and super cups. Interpretation — in [forecast rules](docs/rules/forecast.md#head-to-head).

## Summary

{summary}{note}

## Matches by opponent

{sections}
'''
