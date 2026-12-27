"""Current form in every official competition: form.md."""
from services.match_data.analysis import LAST, VENUE_NAMES, record, result_letter, side_stats
from services.match_data.markdown import MISSING, day, day_and_time, mean, number, score, table
from services.match_data.matches import CURRENT_SEASON, all_match_stats, season_name, team_matches, upcoming

NEXT = 6


def summary_row(title, matches, team_id, stats):
    total = record(matches, team_id, stats)
    letters = ' '.join(result_letter(match, team_id) for match in matches[-LAST:])
    return (title, total.played, f'{total.won}-{total.drawn}-{total.lost}', f'{total.scored}:{total.conceded}',
            number(total.points_per_match), number(mean(total.expected_for)), number(mean(total.expected_against)),
            len(total.expected_for), letters)


def summary_table(finished, team_id, stats):
    """Compare recent form with the season, home with away, and the league with cups."""
    home = [match for match in finished if match.venue(team_id) == 'home']
    away = [match for match in finished if match.venue(team_id) == 'away']
    league = [match for match in finished if match.is_league]
    other = [match for match in finished if not match.is_league]
    groups = (
        (f'Last {LAST}', finished[-LAST:]), ('Last 10', finished[-10:]), ('Full season', finished),
        ('Home, season', home), (f'Home, last {LAST}', home[-LAST:]),
        ('Away, season', away), (f'Away, last {LAST}', away[-LAST:]),
        ('Premier League', league), ('Cups and Europe', other),
    )
    return table(
        ['Matches', 'Played', 'W-D-L', 'Goals', 'Points per match', 'xG', 'xG against', 'Matches with xG', 'Recent results'],
        [summary_row(title, matches, team_id, stats) for title, matches in groups if matches],
    )


def whole(stats, key):
    return MISSING if key not in stats else str(round(stats[key]))


def match_row(match, team_id, stats, previous):
    own, rival = side_stats(stats[match.id], match, team_id)
    rest = (match.kickoff.date() - previous.kickoff.date()).days if previous else None
    return (
        day(match.kickoff), match.competition, VENUE_NAMES[match.venue(team_id)], match.opponent(team_id),
        f'{result_letter(match, team_id)} {score(match)}',
        f"{number(own.get('expectedGoals'))} : {number(rival.get('expectedGoals'))}",
        f"{whole(own, 'totalScoringAtt')} : {whole(rival, 'totalScoringAtt')}",
        f"{whole(own, 'possessionPercentage')}%", rest or MISSING,
    )


def matches_table(finished, team_id, stats):
    rows = [match_row(match, team_id, stats, finished[index - 1] if index else None)
            for index, match in enumerate(finished)]
    return table(['Date', 'Competition', 'Venue', 'Opponent', 'Score', 'xG', 'Shots', 'Possession', 'Days since previous match'],
                 rows[::-1])


def fixtures_table(coming, team_id):
    return table(['Date, Kyiv', 'Competition', 'Venue', 'Opponent'],
                 [(day_and_time(match.kickoff), match.competition, VENUE_NAMES[match.venue(team_id)],
                   match.opponent(team_id)) for match in coming[:NEXT]])


def render(club):
    matches = team_matches(club.id, CURRENT_SEASON)
    finished = [match for match in matches if match.finished]
    coming = upcoming(matches)
    stats = all_match_stats(finished)
    return f'''## Summary

All official matches this season {season_name(CURRENT_SEASON)}, excluding friendlies. Results run from oldest to newest. The xG columns show per-match averages.

{summary_table(finished, club.id, stats)}

## Season matches

Score — home : away. The xG and shots columns list this team first. A dash marks unavailable data.

{matches_table(finished, club.id, stats)}

## Upcoming matches

{fixtures_table(coming, club.id)}
'''
