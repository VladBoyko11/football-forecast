"""Five finished seasons and the current one: seasons.md."""
from services.match_data.analysis import record
from services.match_data.markdown import number, table
from services.match_data.matches import SEASONS, league_matches, season_name, season_stats, standing, team_matches


def split_cells(part):
    return (part['played'], f"{part['won']}-{part['drawn']}-{part['lost']}",
            f"{part['goals_for']}:{part['goals_against']}", part['points'], number(part['points'] / part['played'] if part['played'] else None))


def league_table(rows):
    return table(
        ['Season', 'Rank', 'Matches', 'W-D-L', 'Goals', 'Points', 'Points per match'],
        [(season_name(season), row['overall']['position'], *split_cells(row['overall'])) for season, row in rows.items()],
    )


def venue_table(rows):
    body = []
    for season, row in rows.items():
        for title, part in (('at home', row['home']), ('away', row['away'])):
            body.append((season_name(season), title, *split_cells(part)))
    return table(['Season', 'Venue', 'Matches', 'W-D-L', 'Goals', 'Points', 'Points per match'], body)


def check_text(team_id, rows):
    """Compare the official table with a count over matches and explain every difference."""
    notes = []
    for season, row in rows.items():
        played = [match for match in league_matches(season) if match.finished and team_id in (match.home_id, match.away_id)]
        total, overall = record(played, team_id), row['overall']
        if (total.scored, total.conceded, total.played) != (overall['goals_for'], overall['goals_against'], overall['played']):
            notes.append(f'{season_name(season)} — standings and match results disagree, verify before use')
        elif total.points != overall['points']:
            notes.append(f'{season_name(season)} — from matches {total.points} points, in standings {overall["points"]}: league deduction')
    absent = ', '.join(season_name(season) for season in SEASONS if season not in rows)
    text = f'Discrepancies with match totals: {"; ".join(notes)}.' if notes else 'Checked against match totals, no differences.'
    return f'{text} Outside the Premier League: {absent}.' if absent else text


def style_table(team_id, seasons):
    body = []
    for season in seasons:
        stats = season_stats(team_id, season)
        played = stats.get('gamesPlayed')
        if not played:
            continue
        body.append((
            season_name(season), number(stats['expectedGoals'] / played), number(stats['goals'] / played),
            number(stats['goalsConceded'] / played), number((stats['totalShots'] + stats['blockedShots']) / played, 1),
            f"{number(stats['possessionPercentage'], 1)}%", int(stats.get('cleanSheets', 0)),
        ))
    return table(['Season', 'xG per match', 'Goals per match', 'Conceded per match', 'Shots per match', 'Possession',
                  'Clean sheets'], body)


def competitions_table(team_id):
    body = []
    for season in SEASONS:
        finished = [match for match in team_matches(team_id, season) if match.finished]
        for competition in dict.fromkeys(match.competition for match in finished if not match.is_league):
            played = [match for match in finished if match.competition == competition]
            total, last = record(played, team_id), played[-1]
            scored, conceded = last.goals(team_id)
            shootout = f' (pens. {last.shootout(team_id)})' if last.penalties else ''
            body.append((season_name(season), competition, total.played, f'{total.won}-{total.drawn}-{total.lost}',
                         f'{total.scored}:{total.conceded}', f'{last.opponent(team_id)} {scored}:{conceded}{shootout}'))
    return table(['Season', 'Competition', 'Matches', 'W-D-L', 'Goals', 'Last match'], body)


def render(club):
    rows = {season: row for season in SEASONS if (row := standing(club.id, season))}
    return f'''## Premier League by season

{league_table(rows)}

{check_text(club.id, rows)}

## Home and away

{venue_table(rows)}

## Premier League style of play

{style_table(club.id, rows)}

## Other competitions

Score in column “Last match” — team goals first. Shootout wins count as draws. Championship — including play-offs. Championship and super cup matches [are not available for every season](docs/rules/sources.md#gaps).

{competitions_table(club.id)}
'''
