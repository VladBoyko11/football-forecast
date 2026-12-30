"""Players, recent line-ups and absences: squad.md."""
from datetime import date

from services.match_data.analysis import LAST, LINEUP_WINDOW, expected_lineup, player_seasons
from services.match_data.lineup_text import expected_text
from services.match_data.markdown import MISSING, number, table
from services.match_data.matches import CURRENT_SEASON, team_matches
from services.match_data.squads import DUTIES, availability, departed, takers, team_lineups


def position(status, season):
    """Prefer where he has played this season, so both tables of the page agree."""
    return season.position if season and season.position != MISSING else status.position


def absences_table(statuses, players):
    rows = []
    for status in sorted(statuses.values(), key=lambda item: item.news_date, reverse=True):
        if status.has_left or status.label == 'available':
            continue
        season = players.get(status.player_id)
        rows.append((season.name if season else status.name, position(status, season), status.label, status.news or MISSING,
                     status.news_date or MISSING, season.starts if season else 0, season.minutes if season else 0))
    return table(['Player', 'Position', 'Status', 'Source update', 'Update date', 'Season starts', 'Minutes'], rows)


def departures(gone, players):
    """List only those who left after playing for the club this season."""
    return ', '.join(sorted(player.name for player in players.values() if player.player_id in gone)) or 'none'


def with_status(status):
    return status.name if status.label == 'available' else f'{status.name} ({status.label})'


def takers_table(statuses):
    """Show who takes set pieces, the first choice first."""
    return table(['Set piece', 'Takers in order'],
                 [(duty, ', '.join(map(with_status, takers(statuses, duty))) or MISSING) for duty in DUTIES])


def joined(status):
    return f'{date.fromisoformat(status.joined):%d.%m.%Y}' if status and status.joined else MISSING


def fantasy_cells(status):
    if status is None:
        return MISSING, MISSING, MISSING, 'missing from Fantasy'
    cards = f'{status.yellow_cards} ⚠' if status.ban_risk else status.yellow_cards
    expected = f'{number(status.expected_goals, 1)}+{number(status.expected_assists, 1)}'
    return expected, number(status.form, 1), cards, status.label


def players_table(players, statuses, gone, played):
    rows = [
        (player.name, player.position, f'{player.starts}/{played}', player.minutes, f'{player.recent_starts}/{LAST}',
         player.recent_minutes, f'{player.goals}+{player.assists}', *fantasy_cells(statuses.get(player.player_id)),
         joined(statuses.get(player.player_id)))
        for player in sorted(players.values(), key=lambda item: -item.minutes) if player.player_id not in gone
    ]
    return table(['Player', 'Position', 'Starts', 'Minutes', f'Starts in last {LAST}', f'Minutes in {LAST}',
                  'Goals+assists', 'xG+xA in the Premier League', 'Form', 'League yellow cards', 'Status', 'Joined'], rows)


def render(club):
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished]
    lineups = team_lineups(matches, club.id)
    statuses, gone, players = availability(club.id), departed(club.id), player_seasons(lineups)
    league = [lineup for match, lineup in zip(matches, lineups) if match.is_league]
    if not league:
        raise SystemExit(f'{club.name}: no completed Premier League matches this season, too early to assess lineups')
    return f'''Coach named for the last match — {lineups[-1].manager}.

## Unavailable or doubtful

{absences_table(statuses, players)}

Played this season, but no longer at the club: {departures(gone, players)}.

## Expected lineup

Formation from the last Premier League game. The model selects available players using three criteria: starts in the last {LINEUP_WINDOW} Premier League matches, weighted towards the latest game, starts in this role and the usual position. Method and accuracy — in [rules](docs/rules/lineups.md#before-publication). Rows — goalkeeper to attack, each row from right to left. In parentheses — chance of playing for doubtful players. The official lineup appears about 75 minutes before kickoff. All season lineups and units — in [lineups](team:{club.slug}/lineups).

{expected_text(expected_lineup(league, statuses, gone, lineups), statuses)}

## Set-piece takers

From the club's order in Fantasy. It changes with injuries, so check the last matches.

{takers_table(statuses)}

## Player form

Minutes, goals and assists — in all official matches this season. xG, xA, yellow cards and “Form” (average Fantasy points over 30 days) — Premier League only. ⚠ — the next booking brings a suspension, by the league's count. “Joined” — the date of joining the club.

{players_table(players, statuses, gone, len(matches))}
'''
