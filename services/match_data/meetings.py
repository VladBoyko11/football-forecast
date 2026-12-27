"""Earlier meetings of two teams in every official competition."""
from services.match_data.matches import SEASONS, team_matches


def finished_matches(team_id):
    return [match for season in SEASONS for match in team_matches(team_id, season) if match.finished]


def meetings(matches, rival_id):
    """Return matches against the rival, the newest first."""
    return [match for match in matches if rival_id in (match.home_id, match.away_id)][::-1]
