"""European competitions of the covered seasons: europe.md."""
from services.match_data.analysis import VENUE_NAMES, record, result_letter
from services.match_data.europe import FINAL, STAGES, european_history, finished_european, is_european, stage_name
from services.match_data.markdown import MISSING, day, day_and_time, number, score, table
from services.match_data.matches import SEASONS, league_matches, season_name, team_matches, upcoming

NO_MATCHES = 'No European matches, at least in the main stages.'


def results(total):
    return f'{total.won}-{total.drawn}-{total.lost}' if total.played else MISSING


def by_venue(matches, team_id, venue):
    return results(record([match for match in matches if match.venue(team_id) == venue], team_id))


def seasons_table(history, team_id):
    rows = []
    for season, campaigns in history.items():
        if not campaigns:
            rows.append((season_name(season), 'did not play', *[MISSING] * 7))
        for campaign in campaigns:
            total = record(campaign.played, team_id)
            rows.append((season_name(season), campaign.competition, f'**{campaign.result(team_id)}**', total.played,
                         results(total), f'{total.scored}:{total.conceded}', number(total.points_per_match),
                         by_venue(campaign.played, team_id, 'home'), by_venue(campaign.played, team_id, 'away')))
    return table(['Season', 'Competition', 'Stage reached', 'Matches', 'W-D-L', 'Goals', 'Points per match', 'Home', 'Away'], rows)


def comparison_row(title, matches, team_id):
    total = record(matches, team_id)
    if not total.played:
        return (title, 0, *[MISSING] * 4)
    return (title, total.played, results(total), number(total.points_per_match),
            number(total.scored / total.played), number(total.conceded / total.played))


def comparison_table(european, team_id):
    """Set Europe beside the league over the same seasons."""
    seasons = {match.season for match in european}
    league = [match for season in SEASONS if season in seasons for match in league_matches(season)
              if match.finished and team_id in (match.home_id, match.away_id)]
    rows = [comparison_row(title, matches, team_id) for title, matches in (
        ('European competitions', european),
        ('European home games', [match for match in european if match.venue(team_id) == 'home']),
        ('European away games', [match for match in european if match.venue(team_id) == 'away']),
        ('European competitions, knockout rounds', [match for match in european if match.stage in STAGES]),
        ('Premier League in the same seasons', league),
    )]
    return table(['Matches', 'Played', 'W-D-L', 'Points per match', 'Scored', 'Conceded'], rows)


def outcome_text(tie, team_id):
    won = tie.is_won(team_id)
    if won is None:
        return 'pending'
    if tie.stage == FINAL:
        return 'won' if won else 'lost'
    return 'advanced' if won else 'eliminated'


def ties_table(history, team_id):
    rows = []
    for season, campaigns in history.items():
        for campaign in campaigns:
            for tie in campaign.ties:
                scored, conceded = tie.goals(team_id)
                shootout = tie.matches[-1].shootout(team_id)
                total = f'{scored}:{conceded}' + (f' (pens. {shootout})' if shootout else '')
                legs = ', '.join('{}:{}'.format(*match.goals(team_id)) for match in tie.matches if match.finished)
                rows.append((season_name(season), campaign.competition, tie.stage, tie.opponent, legs or MISSING, total,
                             outcome_text(tie, team_id)))
    return table(['Season', 'Competition', 'Stage', 'Opponent', 'Matches', 'Total', 'Outcome'], rows[::-1]) if rows else 'No knockout rounds.'


def matches_table(matches, team_id):
    return table(['Date', 'Competition', 'Stage', 'Venue', 'Opponent', 'Score', 'Outcome'],
                 [(day(match.kickoff), match.competition, stage_name(match), VENUE_NAMES[match.venue(team_id)],
                   match.opponent(team_id), score(match), result_letter(match, team_id)) for match in matches[::-1]])


def coming_text(team_id):
    coming = [match for match in upcoming(team_matches(team_id, SEASONS[-1])) if is_european(match)]
    if not coming:
        return 'No scheduled matches.'
    return '; '.join(f'{day_and_time(match.kickoff)} — {match.opponent(team_id)}, {VENUE_NAMES[match.venue(team_id)]}'
                     for match in coming) + '. Kyiv time.'


def render(club):
    history = european_history(club.id)
    european = finished_european(club.id)
    present = [season for season, campaigns in history.items() if campaigns]
    sections = '\n\n'.join(
        f'### {season_name(season)}\n\n'
        f'{matches_table([match for match in european if match.season == season], club.id)}'
        for season in reversed(present)) or NO_MATCHES
    return f'''European seasons: {len(present)} of {len(SEASONS)}, including the current season. Qualifying rounds and some super cups are missing. See [coverage gaps](docs/rules/sources.md#gaps). Interpretation — in [forecast rules](docs/rules/forecast.md#european-competitions).

## Results by season

{seasons_table(history, club.id)}

## Europe vs Premier League

Includes only seasons with European matches. Differences in opposition limit this comparison to team performance.

{comparison_table(european, club.id) if european else NO_MATCHES}

## Knockout rounds

Score — team goals first, matches in order.

{ties_table(history, club.id)}

## Upcoming European matches

{coming_text(club.id)}

## All matches

{sections}
'''
