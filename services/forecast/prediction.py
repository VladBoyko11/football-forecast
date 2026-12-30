"""Expected goals step by step: team strength, line-ups and formations."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
import json

from services.match_data.analysis import ExpectedLineup, expected_lineup
from services.match_data.history import career_lines, league_chances
from services.match_data.markdown import day_and_time
from services.match_data.matches import CURRENT_SEASON, SEASONS, all_match_stats, league_history, season_name, team_matches
from services.match_data.squads import Lineup, availability, departed, match_lineup, team_lineups
from services.model.formations import formation_matches, pair_effects, shift
from services.model.goals import fit
from services.model.ratings import lineup_factor


@dataclass
class TeamView:
    """One team as it stood before the kick-off."""
    club: object
    finished: list
    stats: dict
    lineups: list
    statuses: dict
    gone: set
    lineup: ExpectedLineup
    published: Lineup

    @property
    def league_lineups(self):
        return [lineup for match, lineup in zip(self.finished, self.lineups) if match.is_league]


@dataclass
class Prediction:
    """Expected goals after every step, each step as (title, home and away means, reason)."""
    steps: list

    @property
    def means(self):
        return self.steps[-1][1]


def find_fixture(home, away):
    """Return the next league or cup match of the pair at the ground of the first club."""
    now = datetime.now(timezone.utc)
    matches = [match for match in team_matches(home.id, CURRENT_SEASON)
               if not match.finished and match.home_id == home.id and match.away_id == away.id]
    for match in matches:
        if match.kickoff > now:
            return match
    if matches:
        raise SystemExit(f'Match {home.name} – {away.name} already started at {day_and_time(matches[-1].kickoff)}, too late to forecast')
    raise SystemExit(f'No upcoming match {home.name} – {away.name} in season {season_name(CURRENT_SEASON)}')


def rule_out(teams_statuses, names):
    """Mark players the agent knows to be absent, when Fantasy does not show it yet."""
    for name in names:
        found = [(statuses, player_id) for statuses in teams_statuses for player_id, status in statuses.items()
                 if status.name.lower() == name.lower()]
        if len(found) != 1:
            known = ', '.join(sorted(status.name for statuses in teams_statuses for status in statuses.values()
                                     if not status.has_left))
            raise SystemExit(f'Players named “{name}” found {len(found)}, expected exactly one. Available: {known}')
        statuses, player_id = found[0]
        statuses[player_id] = replace(statuses[player_id], status='n', news='Ruled out by the club')


def choose_lineup(published, league_lineups, lineups, statuses, gone):
    """Take the published line-up, or expect one until it is out.

    When the source has the starters but not the formation yet, the last league formation stands in.
    """
    if published.is_published:
        known = {player.player_id: player.position for lineup in lineups for player in lineup.starters + lineup.substitutes}
        starters = [replace(player, position=known.get(player.player_id, player.position)) if player.position == '—' else player
                    for player in published.starters]
        return ExpectedLineup(published.formation or league_lineups[-1].formation, starters, [], True, is_official=True,
                              is_formation_known=bool(published.formation))
    return expected_lineup(league_lineups, statuses, gone, lineups)


def view(club, fixture, statuses, include_stats=True):
    cutoff = min(fixture.kickoff, datetime.now(timezone.utc))
    finished = [match for match in team_matches(club.id, CURRENT_SEASON)
                if match.finished and match.kickoff < cutoff]
    if not any(match.is_league for match in finished):
        raise SystemExit(f'{club.name}: no completed Premier League matches this season, insufficient data for a forecast')
    lineups, gone = team_lineups(finished, club.id), departed(club.id)
    league = [lineup for match, lineup in zip(finished, lineups) if match.is_league]
    published = match_lineup(fixture, club.id)
    lineup = choose_lineup(published, league, lineups, statuses, gone)
    stats = all_match_stats(finished) if include_stats else {}
    return TeamView(club, finished, stats, lineups, statuses, gone, lineup, published)


def view_teams(fixture, home, away, absent=(), include_stats=True):
    statuses = [availability(club.id) for club in (home, away)]
    rule_out(statuses, absent)
    return [view(club, fixture, found, include_stats) for club, found in zip((home, away), statuses)]


def lineup_key(fixture, teams):
    """Bind the analyst’s evidence to the fixture and both selections after the live refresh."""
    inputs = [fixture.id, fixture.kickoff.isoformat()]
    for team in teams:
        lineup = team.lineup
        starters = [(player.player_id, player.position) for player in lineup.starters]
        absences = sorted((key, status.status, status.chance) for key, status in team.statuses.items()
                          if (status.is_out or status.is_doubtful) and not status.has_left)
        inputs.append((team.club.id, lineup.is_official, lineup.is_formation_known, lineup.formation, starters, absences))
    return sha256(json.dumps(inputs).encode()).hexdigest()


def lineup_reason(team, change):
    kind = 'official' if team.lineup.is_official else 'expected'
    if change is None:
        return f'{team.club.name}: lineup not compared, too few players or matches'
    if abs(change) < 0.05:
        return f'{team.club.name}: {kind} lineup creates as much as usual'
    word = 'more' if change > 0 else 'less'
    return f'{team.club.name}: {kind} lineup creates {abs(change):.2f} xG+xA {word} than usual'


def formation_reason(pair, effect, value):
    title = ' vs '.join(formation or 'unknown formation' for formation in pair)
    if not all(pair):
        return f'{title}: source provides no formation, effect not estimated'
    if pair[0] == pair[1]:
        return f'{title}: same formations, no effect'
    if effect is None:
        return f'{title}: no such Premier League meetings, no effect'
    return f'{title}: games with this pairing — {effect.matches}, goal difference {value:+.2f} for the home team'


def predict(fixture, home, away, *, before=None):
    """Expect goals step by step. With a moment only the league matches that kicked off before it count."""
    history = [match for match in league_history() if before is None or match.kickoff < before]
    chances, career = league_chances(), career_lines()
    means = fit(history, fixture.kickoff, chances).expected_goals(fixture.home_id, fixture.away_id)
    steps = [('Team strength, home and away', means,
              f'goals and xG in Premier League matches since {season_name(SEASONS[0])}, recent matches carry more weight')]
    changes = [lineup_factor(team.lineup.starters, team.league_lineups, career) for team in (home, away)]
    means = means[0] * changes[0][0], means[1] * changes[1][0]
    steps.append(('Lineups', means, '; '.join(lineup_reason(team, change) for team, (_, change) in zip((home, away), changes))))
    pair = home.lineup.formation, away.lineup.formation
    matches = formation_matches(history, fixture.kickoff, chances=chances) if all(pair) else []
    effect = pair_effects(matches).get(pair)
    value = effect.shrunk if effect else 0.0
    means = shift(means, value)
    reason = formation_reason(pair, effect, value)
    if not all(team.lineup.is_formation_known for team in (home, away)):
        reason += '. The source has yet to publish the formations, using the last Premier League match'
    steps.append(('Formations', means, reason))
    return Prediction(steps)
