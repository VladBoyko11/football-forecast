"""European campaigns of a team: stages, ties and where each one ended."""
from dataclasses import dataclass, field
from itertools import groupby

from services.match_data.matches import CURRENT_SEASON, SEASONS, UEFA_COMPETITIONS, team_matches

STAGES = {
    'Play-Offs': 'play-offs',
    'Round of 16': 'round of 16',
    'Quarter-Finals': 'quarter-final',
    'Semi-Finals': 'semi-final',
    'Final': 'final',
}
FINAL = STAGES['Final']
FIRST_LEAGUE_PHASE = 2024


def stage_name(match):
    """Name the stage in English. Groups gave way to one common table in 2024."""
    return STAGES.get(match.stage) or ('league phase' if match.season >= FIRST_LEAGUE_PHASE else 'group stage')


@dataclass
class Tie:
    """One knock-out opponent, one or two matches."""
    stage: str
    opponent: str
    matches: list

    def goals(self, team_id):
        pairs = [match.goals(team_id) for match in self.matches if match.finished]
        return sum(pair[0] for pair in pairs), sum(pair[1] for pair in pairs)

    def is_won(self, team_id):
        """Tell who went through, by the shootout when the goals are equal. None until it is decided."""
        if not all(match.finished for match in self.matches):
            return None
        scored, conceded = self.goals(team_id)
        shootout = self.matches[-1].shootout(team_id)
        if scored == conceded and shootout:
            scored, conceded = map(int, shootout.split(':'))
        return None if scored == conceded else scored > conceded


@dataclass
class Campaign:
    season: int
    competition: str
    matches: list
    ties: list = field(default_factory=list)

    @property
    def played(self):
        return [match for match in self.matches if match.finished]

    @property
    def is_running(self):
        return self.season == CURRENT_SEASON and any(not match.finished for match in self.matches)

    def result(self, team_id):
        """Return how far the team went."""
        if not self.ties:
            stage = stage_name(self.matches[-1])
            return f'{stage}, in progress' if self.is_running else stage
        last = self.ties[-1]
        won = last.is_won(team_id)
        if last.stage == FINAL and won is not None:
            return 'winner' if won else 'runner-up'
        if won is None:
            return f'{last.stage}, in progress'
        return f'{last.stage}, advanced' if won else last.stage


def is_european(match):
    return match.competition in UEFA_COMPETITIONS


def knockout_ties(matches, team_id):
    knockout = [match for match in matches if match.stage in STAGES]
    return [Tie(STAGES[stage], opponent, list(pair)) for (stage, opponent), pair in
            groupby(knockout, key=lambda match: (match.stage, match.opponent(team_id)))]


def campaigns(matches, team_id):
    """Split matches of one season by European competition."""
    found = {}
    for match in matches:
        if is_european(match):
            found.setdefault(match.competition, []).append(match)
    return [Campaign(played[0].season, competition, played, knockout_ties(played, team_id))
            for competition, played in found.items()]


def finished_european(team_id):
    """Return finished European matches of every covered season, the oldest first."""
    return [match for season in SEASONS for match in team_matches(team_id, season) if match.finished and is_european(match)]


def european_history(team_id):
    """Return {season: campaigns}, an empty list for a season without European football."""
    return {season: campaigns(team_matches(team_id, season), team_id) for season in SEASONS}
