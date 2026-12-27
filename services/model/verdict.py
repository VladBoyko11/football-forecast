"""One concrete forecast instead of probabilities: the winner, the score and the total."""
from dataclasses import dataclass

from services.model.goals import outcome, score_grid

LINE = 2
CONFIDENCE = ((0.45, 'low'), (0.6, 'medium'), (1.0, 'high'))


@dataclass(frozen=True)
class Verdict:
    """The winner, the score and the total never contradict each other."""
    result: str
    home_goals: int
    away_goals: int
    confidence: str

    @property
    def total(self):
        return self.home_goals + self.away_goals

    @property
    def is_over(self):
        return self.total > LINE

    @property
    def both_score(self):
        return self.home_goals > 0 and self.away_goals > 0


def result_of(home_goals, away_goals):
    return 'home' if home_goals > away_goals else 'away' if home_goals < away_goals else 'draw'


def choose(home_mean, away_mean):
    """Pick the likeliest result, then the likelier side of 2.5 goals, then the best score that fits both."""
    chances = outcome(home_mean, away_mean)
    results = {'home': chances.home, 'draw': chances.draw, 'away': chances.away}
    result = max(results, key=results.get)
    is_over = chances.over >= 0.5
    fitting = {score: chance for score, chance in score_grid(home_mean, away_mean).items()
               if result_of(*score) == result and (sum(score) > LINE) == is_over}
    home_goals, away_goals = max(fitting, key=fitting.get)
    confidence = next(name for limit, name in CONFIDENCE if results[result] <= limit)
    return Verdict(result, home_goals, away_goals, confidence)
