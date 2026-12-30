"""Bring source responses into .cache. Only this step goes online for the data, readers use what it leaves.

python3 -m services.match_data.download refreshes every club and season. For one or two clubs use services.teams --refresh.
"""
from datetime import date, datetime, timedelta, timezone

from services.context.texts import team_text
from services.match_data import facts, restarts, source
from services.match_data.clubs import CLUBS
from services.match_data.coaches import spell_seasons
from services.match_data.matches import (
    CURRENT_SEASON, PAST_SEASONS, SEASONS, fetch_raw_matches, in_order, league_matches, match_settled, season_settled, standings, team_matches)
from services.match_data.meetings import MEETING_SEASONS
from services.match_data.memory import forget
from services.match_data.snapshots import (
    LEAGUE, all_pages, archive_url, fantasy_url, managers_url, match_resources, player_url, standings_url, totals_url)
from services.match_data.source import HOUR, SourceError, fetch, fetch_many, mark_unfinished, parse_csv, unfinished_refresh
from services.match_data.squads import fantasy_players
from services.match_data.stored import part, season_facts, season_file

LINEUPS_EXPECTED = timedelta(hours=3)
COMPLETE = 'complete-download'


def complete_file():
    return source.CACHE / COMPLETE


def is_complete():
    """Tell whether every club and season has ever been downloaded to the end and is still there."""
    return complete_file().is_file() and are_seasons_readable()


def are_seasons_readable():
    """Tell whether the season files hold what the code needs now. If one is lost or older than STATS, only a complete download can write it again."""
    return all(season_facts(season) for season in PAST_SEASONS) and bool(season_facts(CURRENT_SEASON) or not season_file(CURRENT_SEASON).is_file())


def refresh(clubs, *, fresh_schedule=False):
    """Download new data of the clubs and store what is final. The first time download every club and season, and repeat that if it was interrupted.

    A fresh schedule is asked for even when the saved one is minutes old, to see the result of a match that has just ended.
    Until everything has arrived a marker names the teams, and a later refresh of other teams does not remove it for them.
    """
    is_full, broken = not is_complete(), unfinished_refresh() or []
    mark_unfinished(sorted({*broken, *(club.slug for club in clubs)}))
    try:
        download(CLUBS if is_full else clubs, is_full, 0 if fresh_schedule else HOUR)
    finally:
        forget()
    if is_full:
        complete_file().write_text(f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S}\n', encoding='utf-8')
    refreshed = {club.slug for club in (CLUBS if is_full else clubs)}
    mark_unfinished([team for team in broken if team not in refreshed])
    facts.store()


def refresh_lineups(match):
    """Download the line-ups of an upcoming match again, as soon as the source publishes them."""
    fetch(match_resources(match.id)[1], max_age=0)
    forget()


def career_seasons(clubs):
    """Return {(team id, season)} of every job in the stored coach texts of the clubs."""
    wanted = set()
    for club in clubs:
        for job in (team_text(club, 'coach') or {'career': []})['career']:
            if job.get('team_id'):
                start, end = (date.fromisoformat(job[key]) if job.get(key) else None for key in ('from', 'to'))
                wanted |= {(job['team_id'], season) for season in spell_seasons(start, end)}
    return sorted(wanted)


def expected_lineups(matches, now=None):
    """Return matches about to start, or just started, whose line-ups may already be out."""
    now = now or datetime.now(timezone.utc)
    return [match for match in matches if not match.finished and now - LINEUPS_EXPECTED <= match.kickoff <= now + LINEUPS_EXPECTED]


def refresh_sheet(match):
    """Refresh only the line-ups of a finished match."""
    fetch(match_resources(match.id)[1], settled=match_settled(match))


def refresh_match(match):
    """Refresh statistics, line-ups, events and officials of a finished match."""
    for url in match_resources(match.id):
        fetch(url, settled=match_settled(match))


def download_schedules(clubs, seasons, is_full, max_age):
    """Download the schedules and return all their matches. A complete download adds clubs relegated since: model checks need their cups."""
    for season in seasons:
        fetch_raw_matches(f'competition={LEAGUE}', season, max_age=max_age)
    forget()
    teams = {season: {club.id for club in clubs} for season in seasons}
    if is_full:
        for season in seasons:
            teams[season] |= {match.home_id for match in league_matches(season)}
    for season, team_ids in teams.items():
        for team_id in sorted(team_ids, key=int):
            fetch_raw_matches(f'team={team_id}', season, max_age=max_age)
    forget()
    games = {match.id: match for season, team_ids in teams.items() for team_id in team_ids for match in team_matches(team_id, season)}
    games.update((match.id, match) for season in seasons for match in league_matches(season))
    return in_order(games.values())


def download_meetings(clubs):
    """Look up the clubs' matches of older seasons for the head-to-head results. The model does not use these seasons."""
    for club in clubs:
        for season in MEETING_SEASONS:
            if season not in SEASONS:
                fetch_raw_matches(f'team={club.id}', season)
    forget()


def download_details(matches):
    """Download statistics, line-ups, events and commentary: of every league match, and of the cup matches of this season."""
    finished = [match for match in matches if match.finished]
    fetch_many(refresh_match, [match for match in finished if (match.is_league or match.season == CURRENT_SEASON) and not facts.has_details(match)])
    start, _ = restarts.window()
    fetch_many(restarts.download_counts, [
        match for match in finished if match.kickoff >= start and restarts.is_covered(match) and not part(match.id, 'counts')])
    for match in expected_lineups(matches):
        refresh_lineups(match)


def download_tables(clubs, seasons):
    """Download league tables and season totals of the clubs that played in the league."""
    for season in seasons:
        if not facts.whole_table(season):
            fetch(standings_url(season), settled=season_settled(season))
    forget()
    for season in seasons:
        for club in clubs:
            if club.id in standings(season) and club.id not in facts.whole_totals(season):
                fetch(totals_url(club.id, season), settled=season_settled(season))


def download_players(clubs):
    """Download the Fantasy list and recent matches of the clubs' players."""
    fetch(fantasy_url())
    forget()
    teams = {club.id for club in clubs}
    fetch_many(lambda raw: fetch(player_url(raw['id'])), [raw for raw in fantasy_players() if str(raw['team_code']) in teams])


def download_archive():
    """Download past seasons of every player."""
    for season in PAST_SEASONS:
        for name in ('players_raw', 'gws/merged_gw'):
            fetch(archive_url(season, name), settled=season_settled(season), parse=parse_csv)


def download_careers(clubs):
    """Download matches and team sheets from the coaches' jobs at any club, back to the first season of the source."""
    careers = career_seasons(clubs)
    for team_id, season in careers:
        fetch_raw_matches(f'team={team_id}', season)
    forget()
    for team_id, season in careers:
        fetch_many(refresh_sheet, [match for match in team_matches(team_id, season) if match.finished and part(match.id, 'lineups') is None])


def download(clubs, is_full, max_age=HOUR):
    """Download everything the pages of these clubs read. A complete download covers every season."""
    seasons = SEASONS if is_full else (CURRENT_SEASON,)
    download_details(download_schedules(clubs, seasons, is_full, max_age))
    download_meetings(clubs)
    download_tables(clubs, seasons)
    if is_full:
        download_archive()
    all_pages(managers_url(CURRENT_SEASON), fetch)
    download_players(clubs)
    download_careers(clubs)


def main():
    """Refresh every club and season, even when a complete download already exists."""
    complete_file().unlink(missing_ok=True)
    refresh(CLUBS)
    print(f'Downloaded: {len(CLUBS)} clubs, {len(SEASONS)} seasons')


if __name__ == '__main__':
    try:
        main()
    except SourceError as error:
        raise SystemExit(f'Source unavailable, the download is not complete. Run it again: {error}')
