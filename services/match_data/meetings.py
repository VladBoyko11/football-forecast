"""Earlier meetings of two teams in every official competition, looked up from the source and kept only in .cache."""
from services.match_data.matches import CURRENT_SEASON, team_matches

MEETING_SEASONS = tuple(range(CURRENT_SEASON - 5, CURRENT_SEASON + 1))
NO_CHAMPIONSHIP = 2023


def finished_matches(team_id):
    return [match for season in MEETING_SEASONS for match in team_matches(team_id, season) if match.finished]


def meetings(matches, rival_id):
    """Return matches against the rival, the newest first."""
    return [match for match in matches if rival_id in (match.home_id, match.away_id)][::-1]


def lacks_league_season(team_ids):
    """Tell whether league meetings may be missing: the source has no Championship of 2023/24, so clubs outside the top league show only cups."""
    return NO_CHAMPIONSHIP in MEETING_SEASONS and not any(
        match.is_league for team_id in team_ids for match in team_matches(team_id, NO_CHAMPIONSHIP) if team_id in (match.home_id, match.away_id))
