"""The verdict and everything behind it before one match, as Markdown."""
from services.forecast.prediction import find_fixture, predict, view_teams
from services.match_data.analysis import LAST, VENUE_NAMES, compare_lineup, player_seasons, record, result_letter
from services.match_data.europe import european_history, finished_european
from services.match_data.lines import DEFENCE, line_players, line_uses
from services.match_data.lineup_text import by_lines, by_rows, expected_text, names
from services.match_data.markdown import day, day_and_time, mean, number, percent, score, table
from services.match_data.matches import CURRENT_SEASON, SEASONS, league_history, season_name, standing, team_matches, upcoming
from services.match_data.meetings import MEETING_SEASONS, NO_CHAMPIONSHIP, finished_matches, lacks_league_season, meetings
from services.model.goals import outcome
from services.model.coach import CoachError, against, formation_groups, profile, results as coach_results
from services.model.coach import load as load_coach
from services.model.lineup_quality import Season, judge_team, quality_text
from services.model.morale import USABLE_DAYS, MoraleError, assess, is_stale, label, load
from services.model.ratings import league_ratings
from services.model.styles import TRAITS, league_styles
from services.model.verdict import LINE, choose

MEETINGS_SHOWN = 10
GOAL_WORDS = {1: 'goal', 2: 'goals', 3: 'goals', 4: 'goals'}
LINES = ('GK', 'DF', 'MF', 'FW')


def team_link(club, page, title):
    """Link a page of the team, read with services.teams."""
    return f'[{title}](team:{club.slug}/{page})'


def goals_text(count):
    return f'{count} {GOAL_WORDS.get(count, "goals")}'


def verdict_text(verdict, home, away):
    """State the forecast in plain results, without probabilities."""
    winner = {'home': home.name, 'away': away.name}.get(verdict.result)
    side = f'{"over" if verdict.is_over else "under"} {LINE}.5'
    return f'''- **Result: {f'winner {winner}' if winner else 'draw'}.**
- **Score: {verdict.home_goals}:{verdict.away_goals}.**
- **Total: {goals_text(verdict.total)}, {side}.**
- Both teams to score: {'yes' if verdict.both_score else 'no'}.
- Confidence: {verdict.confidence}.'''


def steps_table(prediction):
    return table(['Step', 'Expected goals', 'Reason'],
                 [(title, f'{number(home)} : {number(away)}', reason) for title, (home, away), reason in prediction.steps])


def form_rows(team, venue):
    at_venue = [match for match in team.finished if match.venue(team.club.id) == venue]
    for title, matches in ((f'last {LAST}, all competitions', team.finished[-LAST:]), ('season, all competitions', team.finished),
                           (f'season {VENUE_NAMES[venue]}', at_venue), (f'last {LAST} {VENUE_NAMES[venue]}', at_venue[-LAST:])):
        total = record(matches, team.club.id, team.stats)
        yield (team.club.name, title, total.played, results(total), f'{total.scored}:{total.conceded}',
               number(total.points_per_match), f'{number(mean(total.expected_for))} : {number(mean(total.expected_against))}',
               ' '.join(result_letter(match, team.club.id) for match in matches[-LAST:]))


def form_table(home, away):
    return table(['Team', 'Matches', 'Played', 'W-D-L', 'Goals', 'Points per match', 'xG : xG against', 'Results'],
                 [*form_rows(home, 'home'), *form_rows(away, 'away')])


def rest_text(team, fixture):
    last = team.finished[-1]
    days = (fixture.kickoff.date() - last.kickoff.date()).days
    recent = sum((fixture.kickoff - match.kickoff).days < 21 for match in team.finished)
    place = standing(team.club.id, CURRENT_SEASON)['overall']['position']
    return f'{team.club.name}: Premier League position — {place}, days since the previous match — {days}, matches in three weeks — {recent}'


def ratings_table(teams, ratings):
    """Compare the starters line by line."""
    known, rows = {rating.player_id: rating for rating in ratings}, []
    for position in LINES:
        cells = [position]
        for team in teams:
            players = [known[player.player_id] for player in team.lineup.starters
                       if player.position == position and player.player_id in known]
            cells += [number(mean([player.estimate for player in players]), 1),
                      ', '.join(f'{player.name} {number(player.estimate, 1)}' for player in players)]
        rows.append(cells)
    return table(['Unit', teams[0].club.name, 'Players', teams[1].club.name, 'Players'], rows)


def tactics_text(teams):
    styles = league_styles(league_history())[CURRENT_SEASON]
    lines = []
    for team in teams:
        strong = ', '.join(trait.title.lower() for trait in TRAITS if styles[team.club.id].has(trait)) or 'no clear strength'
        shape = team.lineup.formation if team.lineup.is_formation_known else 'pending'
        lines.append(f'- {team.club.name}: formation {shape}, strong Premier League style — {strong}. '
                     f'Details: {team_link(team.club, "tactics", "formations and tactics")}.')
    return '\n'.join(lines)


def europe_table(teams):
    """Show how far each team went in Europe season by season."""
    rows = []
    for season in reversed(SEASONS):
        cells = [season_name(season)]
        for team in teams:
            runs = european_history(team.club.id)[season]
            cells.append('; '.join(f'{run.competition}: {run.result(team.club.id)}, {results(record(run.played, team.club.id))}'
                                   for run in runs) or 'did not play')
        rows.append(cells)
    return table(['Season', *(team.club.name for team in teams)], rows)


def results(total):
    return f'{total.won}-{total.drawn}-{total.lost}'


def europe_text(team, fixture):
    """Sum up European matches and name the next match, which may call for rotation."""
    played = finished_european(team.club.id)
    if played:
        total, recent = record(played, team.club.id), played[-LAST:]
        letters = ' '.join(result_letter(match, team.club.id) for match in recent)
        text = f'{results(total)}, goals {total.scored}:{total.conceded}, last {len(recent)}: {letters}'
    else:
        text = 'no matches'
    after = [match for match in upcoming(team_matches(team.club.id, CURRENT_SEASON)) if match.kickoff > fixture.kickoff]
    coming = (f' Next match in {(after[0].kickoff.date() - fixture.kickoff.date()).days} days: {after[0].competition}, '
              f'{after[0].opponent(team.club.id)}.') if after else ''
    return f'- {team.club.name}: {text}.{coming} Details: {team_link(team.club, "europe", "European competitions")}.'


def coach_profile(team):
    """Return the coach and what to say about his description. A broken file never stops the forecast."""
    link = team_link(team.club, 'coach', 'coach')
    try:
        found = profile(team.club, load_coach(team.club))
    except CoachError:
        return profile(team.club), f'the coach description contains errors, check it with services.model.coach, {link}.'
    if found is None:
        return None, ''
    if found.stranger:
        return found, f'profile belongs to another coach, {found.stranger}, a new one is needed, {link}.'
    if not found.data:
        return found, f'career not yet documented, includes only Premier League clubs since {season_name(SEASONS[0])}, {link}.'
    age = f', matches played since then: {found.played_since}' if found.played_since else ''
    return found, f'{found.data["conclusion"]} Reviewed {found.data["updated"]}{age}. Details: {link}.'


def record_text(matches):
    total = coach_results(matches)
    return f'{results(total)}, goals {total.scored}:{total.conceded}' if total.played else 'no matches yet'


def usual_formations(matches):
    known = sum(len(group) for _, group in formation_groups(matches))
    return ', '.join(f'{formation} — {percent(len(group) / known)}' for formation, group in formation_groups(matches)[:2]) or 'no data'


def coaches_text(teams):
    """Compare the coaches: formations now and over the career, results against this rival and each other."""
    described = [coach_profile(team) for team in teams]
    found, rows, notes = [one for one, _ in described], [], []
    for team, (own, note), rival, other in zip(teams, described, teams[::-1], found[::-1]):
        if own is None:
            rows.append((team.club.name, 'unavailable from source', '', '', '', ''))
            continue
        personal = [one for one in own.matches if other and one.rival_id == other.coach.id]
        rows.append((team.club.name, own.coach.name, usual_formations(own.current), usual_formations(own.matches),
                     record_text(against(own.matches, rival.club.id)), record_text(personal) if other else 'coach unknown'))
        notes.append(f'- {own.coach.name}: {note}')
    heads = ['Team', 'Coach', 'Current formations', 'Career formations on record', 'Against this club', 'Against this coach']
    return table(heads, rows) + '\n\n' + '\n'.join(notes)


def past_meetings(home, away):
    """Return the finished meetings of two clubs that the last refresh looked up, the newest first."""
    return meetings(finished_matches(home.id), away.id)


def meetings_line(home, away, matches):
    """Sum up the meetings of two clubs the source has. It says so when a season is missing there."""
    since = season_name(MEETING_SEASONS[0])
    gap = f' League meetings of {season_name(NO_CHAMPIONSHIP)} are missing: the source has no Championship of that season.' \
        if lacks_league_season((home.id, away.id)) else ''
    if not matches:
        return f'The source has no meetings of these teams since {since}.{gap}'
    total = record(matches, home.id)
    ground = record([match for match in matches if match.venue(home.id) == 'home'], home.id)
    return (f'{home.name} vs {away.name} since {since}: {total.won}-{total.drawn}-{total.lost}, '
            f'goals {total.scored}:{total.conceded}, on average {number((total.scored + total.conceded) / total.played, 1)} per match. '
            f'At the home ground: {ground.won}-{ground.drawn}-{ground.lost}, goals {ground.scored}:{ground.conceded}.{gap}')


def head_to_head_text(home, away):
    matches = past_meetings(home, away)
    if not matches:
        return meetings_line(home, away, matches)
    rows = table(['Date', 'Competition', 'Home', 'Score', 'Away'],
                 [(day(match.kickoff), match.competition, match.home, score(match), match.away) for match in matches[:MEETINGS_SHOWN]])
    return f'{meetings_line(home, away, matches)} All matches: {team_link(home, "head-to-head", "head to head")}.\n\n{rows}'


def absence_table(team):
    """Show how much of the team's minutes and goals each unavailable player had this season."""
    players = player_seasons(team.lineups)
    goals = record(team.finished, team.club.id).scored
    rows = []
    for player_id, status in team.statuses.items():
        if status.has_left or status.label == 'available':
            continue
        season = players.get(player_id)
        minutes = season.minutes / (90 * len(team.finished)) if season else 0
        rows.append((season.name if season else status.name, status.position, status.label, status.news, status.news_date,
                     percent(minutes), f'{season.goals} of {goals}' if season else f'0 of {goals}',
                     f'{season.recent_starts}/{LAST}' if season else f'0/{LAST}'))
    rows.sort(key=lambda row: -int(row[5][:-1]))
    if not rows:
        return 'Fantasy reports no absences. Check club news.'
    return table(['Player', 'Position', 'Status', 'News', 'Date', 'Season minutes', 'Team goals', 'Starts in last 5'], rows)


def starting_defence(lineup):
    """Return the back row. A line-up without rows tells defenders only by position."""
    row = line_players(lineup, DEFENCE) if lineup.has_rows else []
    return row or [player for player in lineup.starters if player.position == 'DF']


def defence_text(team):
    """Say how often the starting defenders played together this season and how that went."""
    defenders = starting_defence(team.lineup)
    uses = line_uses(team.finished, team.lineups, lambda lineup: line_players(lineup, DEFENCE))
    ids = {player.player_id for player in defenders}
    together = [match for match, lineup in zip(team.finished, team.lineups)
                if ids == {player.player_id for player in line_players(lineup, DEFENCE)}]
    text = f'Defensive line: {names(defenders)}'
    if together:
        total = record(together, team.club.id)
        text += (f', started together in {total.played} of {len(team.finished)} matches this season, {results(total)}, '
                 f'conceded {number(total.conceded / total.played)} per match')
    else:
        text += ', have not started together this season'
    return (f'{text}. Most frequent this season — {uses[0].names}, matches {len(uses[0].matches)}. '
            f'Details: {team_link(team.club, "lineups", "lineups and units")}.')


def too_old(updated):
    return f'the last morale review, {updated}, is older than {USABLE_DAYS} days, so it is not used. A new one is needed.'


def morale_text(team):
    """Give the score from the agent's review, or say that there is none."""
    link = team_link(team.club, 'morale', 'morale')
    try:
        data = load(team.club)
    except MoraleError:
        return f'- {team.club.name}: the morale assessment contains errors, check it with services.model.morale. This does not affect the forecast.'
    if data is None:
        return f'- {team.club.name}: not assessed for this match, {link}.'
    if is_stale(data):
        return f'- {team.club.name}: {too_old(data["updated"])} {link}.'
    score = assess(team.club, data)[0]
    return f'- {team.club.name}: {number(score, 1)} of 10, {label(score)}. {data["conclusion"]} Details: {link}.'


def line_up_quality_text(team, ratings):
    """Judge the published line-up, never the expected one."""
    if not team.published.is_published:
        return (f'**{team.club.name}:** lineup not yet published, assessment pending. '
                f'Regular lineup and key players: {team_link(team.club, "lineups", "lineups and units")}.')
    season = Season(team.club, team.finished, team.lineups, team.gone, team.statuses)
    return quality_text(season, judge_team(team.published, season, ratings))


def lineup_text(team):
    """Compare the published line-up with the regulars, or give the expected one until it is out."""
    if not team.lineup.is_official:
        return f'Expected, official lineup not yet published. {expected_text(team.lineup, team.statuses)}'
    absent, new = compare_lineup(team.lineup, team.league_lineups)
    shown = by_rows(team.lineup) if team.lineup.has_rows else by_lines(team.lineup.starters)
    shape = team.lineup.formation if team.lineup.is_formation_known else 'formation pending'
    return (f'Official. **{shape}** — {shown}.\n\n'
            f'Recent starters, missing today: {names(absent) or "none"}. '
            f'Not recent starters, starting today: {names(new) or "none"}.')


def chances_table(means):
    result = outcome(*means)
    scores = ', '.join(f'{home}:{away} ({percent(chance)})' for (home, away), chance in result.scores[:3])
    return table(['Home', 'Draw', 'Away', 'Over 2.5', 'Both teams to score', 'Most likely scores'],
                 [(percent(result.home), percent(result.draw), percent(result.away), percent(result.over),
                   percent(result.both_score), scores)])


def render(home_club, away_club, absent=()):
    fixture = find_fixture(home_club, away_club)
    teams = view_teams(fixture, home_club, away_club, absent)
    return detailed(fixture, teams, predict(fixture, *teams))


def detailed(fixture, teams, prediction):
    home, away = teams
    home_club, away_club = home.club, away.club
    ratings = league_ratings()
    sections = '\n\n'.join(
        f'### {team.club.name}\n\n{absence_table(team)}\n\nLineup. {lineup_text(team)}\n\n{defence_text(team)}' for team in teams)
    qualities = '\n\n'.join(line_up_quality_text(team, ratings) for team in teams)
    morale_lines = '\n'.join(morale_text(team) for team in teams)
    europe_lines = '\n'.join(europe_text(team, fixture) for team in teams)
    links = '\n'.join(f'- {club.name}: {team_link(club, "profile", "profile")}, {team_link(club, "form", "form")}, '
                      f'{team_link(club, "squad", "lineups")}, {team_link(club, "ratings", "ratings")}'
                      for club in (home_club, away_club))
    return f'''# {home_club.name} – {away_club.name}

{fixture.competition}, {day_and_time(fixture.kickoff)} Kyiv time. {rest_text(home, fixture)}. {rest_text(away, fixture)}.

## Forecast

{verdict_text(choose(*prediction.means), home_club, away_club)}

## Calculation

{steps_table(prediction)}

Team strength already reflects form. Ratings, tactics, coaching, European performances and head-to-head results did not improve accuracy on past matches. Lineup quality highlights risks. Morale relies on news, with no historical validation. These factors explain the forecast without changing its numerical estimates.

## Form

{form_table(home, away)}

## Starter ratings

{ratings_table(teams, ratings)}

## Formations and tactics

{tactics_text(teams)}

## Coaches

{coaches_text(teams)}

## Absences and lineups

{sections}

## Lineup quality

{qualities}

## Morale

{morale_lines}

## European competitions

{europe_table(teams)}

Overall since {season_name(SEASONS[0])}:

{europe_lines}

## Head to head

{head_to_head_text(home_club, away_club)}

## Probabilities for verification

Omit from the reply unless requested.

{chances_table(prediction.means)}

## Documentation

{links}
'''
