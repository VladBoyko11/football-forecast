"""Bring source responses into the cache before an import. Nothing here writes the database, so a slow source never locks it."""
from datetime import date, datetime, timedelta, timezone
import json

from services.match_data import history, restarts, snapshots
from services.match_data.clubs import CLUBS
from services.match_data.coaches import season_managers, spell_seasons
from services.match_data.matches import CURRENT_SEASON, SEASONS, match_settled
from services.match_data.source import FANTASY, fetch, fetch_many

DETAILED_SEASONS = SEASONS[-4:]
LINEUPS_EXPECTED = timedelta(hours=3)


def career_seasons(db, clubs):
    """Return {(team id, season)} of every job in the stored coach texts of the clubs."""
    wanted = set()
    for club in clubs:
        row = db.execute("SELECT content FROM team_texts WHERE team_id=? AND kind='coach' ORDER BY updated DESC LIMIT 1", (club.id,)).fetchone()
        for job in json.loads(row[0])['career'] if row else []:
            if job.get('team_id'):
                start, end = (date.fromisoformat(job[key]) if job.get(key) else None for key in ('from', 'to'))
                wanted |= {(job['team_id'], season) for season in spell_seasons(start, end)}
    return sorted(wanted)


def recent(matches, now=None):
    """Return finished matches whose details may still change or have never been read in this season."""
    now = now or datetime.now(timezone.utc)
    return [match for match in matches if match.finished and match_settled(match) >= now - timedelta(days=1)]


def expected_lineups(matches, now=None):
    """Return matches about to start, or just started, whose line-ups may already be out."""
    now = now or datetime.now(timezone.utc)
    return [match for match in matches if not match.finished and now - LINEUPS_EXPECTED <= match.kickoff <= now + LINEUPS_EXPECTED]


def download(db, clubs, is_full):
    """Fetch everything the import of these clubs reads. A full download covers every season."""
    seasons = SEASONS if is_full else (CURRENT_SEASON,)
    games = list(snapshots.calendar(clubs, seasons, True, with_league=is_full))
    finished = [match for match in games if match.finished]
    detailed = [match for match in finished if match.season == CURRENT_SEASON or match.is_league and match.season in DETAILED_SEASONS]
    fetch_many(snapshots.refresh_match, detailed)
    fetch_many(snapshots.refresh_sheet, [match for match in finished if match.is_league and match.season not in DETAILED_SEASONS])
    covered, (start, _) = {club.id for club in CLUBS}, restarts.window()
    fetch_many(lambda match: restarts.extract(match, True), [
        match for match in finished if match.kickoff >= start and {match.home_id, match.away_id} & covered])
    for match in expected_lineups(games):
        fetch(snapshots.match_resources(match)[1], max_age=0)
    for season in seasons:
        present = {entry['team']['id'] for entry in snapshots.standings(season, True)}
        for club in clubs:
            if club.id in present:
                snapshots.season_totals(club.id, season, True)
    if is_full:
        for season in history.PAST_SEASONS:
            history.history_rows(season, 'players_raw')
            if season in history.CHANCE_SEASONS:
                history.history_rows(season, 'gws/merged_gw')
    season_managers(CURRENT_SEASON)
    teams = {club.id for club in clubs}
    players = [raw['id'] for raw in fetch(f'{FANTASY}/bootstrap-static/')['elements'] if str(raw['team_code']) in teams]
    fetch_many(lambda player: snapshots.recent_appearances(player, True), players)
    for team_id, season in career_seasons(db, clubs):
        fetch_many(snapshots.refresh_sheet, [match for match in snapshots.club_schedule(team_id, season, True) if match.finished])
