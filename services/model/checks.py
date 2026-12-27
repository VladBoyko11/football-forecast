"""Show whether each factor makes forecasts better: python3 -m services.model.checks."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from math import exp, log
from statistics import mean, pstdev

from services.match_data.coaches import match_sides
from services.match_data.europe import is_european
from services.match_data.history import (
    CHANCE_SEASONS, history_rows, match_appearances, match_key, season_line, season_lines)
from services.match_data.markdown import number, table
from services.match_data.matches import PAST_SEASONS, SEASONS, league_history, season_name, team_matches
from services.match_data.source import SourceError, fetch_many
from services.match_data.positions import POSITION_VALUES, formation_roles, position_status
from services.match_data.squads import match_formations, match_rows
from services.model.formations import FORMATION_SEASONS, PRIOR_MATCHES, expected_history, shift
from services.model.goals import fit, outcome
from services.model.lineup_quality import WEIGHTS
from services.model.ratings import (
    CREATION_BY_POSITION, CREATION_PRIOR_MINUTES, LEAST_LINEUPS, LINEUP_WEIGHT, RATING_PRIOR_MINUTES, RECENT,
    REGULAR_PART, SEASON_DECAY, USUAL_LINEUPS, baselines, full_season, standard_score)
from services.model.verdict import choose, result_of

LINEUP_TUNING_SEASONS = (2023, 2024)
LINEUP_TEST_SEASON = 2025
CHANCES_TEST_SEASONS = (2025, 2026)
FIRST_TEST_MATCHES = 380
VERDICT_SEASONS = (2023, 2024, 2025, 2026)
NEWTON_STEPS = 20
LEAST_MINUTES = 45
LEAST_PLAYED = 6
LEAST_AGAINST, LEAST_COACHED = 2, 15
EUROPEAN_MATCHES = 10
EUROPEAN_PRIOR = 5
LARGEST_WIN = 3
TIRED_DAYS = 4.5


def log_loss(means, match):
    chances = outcome(*means)
    return -log({'home': chances.home, 'draw': chances.draw, 'away': chances.away}[
        result_of(match.home_goals, match.away_goals)])


def compare(title, pairs):
    """Summarise (loss without the factor, loss with it) for the same matches."""
    gains = [without - with_factor for without, with_factor in pairs]
    error = pstdev(gains) / len(gains) ** 0.5
    return (title, len(pairs), number(mean(pair[0] for pair in pairs), 4), number(mean(pair[1] for pair in pairs), 4),
            f'{number(mean(gains), 4)} ± {number(error, 4)}')


def goals_only(season):
    """Forecast a season by goals alone, without expected goals."""
    history, found = league_history(), {}
    matches = [match for match in history if match.season == season and match.finished]
    for _, day in groupby(matches, key=lambda match: match.kickoff.date()):
        played = list(day)
        model = fit(history, min(match.kickoff for match in played), {}, chances_weight=0.0)
        found.update({match.id: model.expected_goals(match.home_id, match.away_id) for match in played})
    return found


def chances_check(history, expected):
    with ProcessPoolExecutor(len(CHANCES_TEST_SEASONS)) as pool:
        plain = {match_id: means for found in pool.map(goals_only, CHANCES_TEST_SEASONS) for match_id, means in found.items()}
    pairs = [(log_loss(plain[match.id], match), log_loss(expected[match.id], match)) for match in history if match.id in plain]
    return compare('xG in team strength', pairs)


def lineup_changes(history):
    """Replay seasons and return {match id: creation of both line-ups against the usual ones}."""
    created, minutes, lineups, changes = defaultdict(float), defaultdict(float), defaultdict(list), {}
    for season in CHANCE_SEASONS:
        for store in (created, minutes):
            for player in store:
                store[player] *= SEASON_DECAY
        positions = {row['code']: season_line(row).position for row in history_rows(season, 'players_raw')}
        played = match_appearances(season)

        def rate(player):
            usual = CREATION_BY_POSITION.get(positions.get(player), CREATION_BY_POSITION['MF'])
            return (created[player] * 90 + CREATION_PRIOR_MINUTES * usual) / (minutes[player] + CREATION_PRIOR_MINUTES)

        for match in (match for match in history if match.season == season and match.finished):
            sides, both = played.get(match_key(match)), []
            for team, rows in (sides or {}).items():
                starters = [row['code'] for row in rows if row['starts'] == '1']
                if len(starters) != 11:
                    continue
                past = lineups[team][-USUAL_LINEUPS:]
                if len(past) >= LEAST_LINEUPS:
                    both.append(sum(map(rate, starters)) - mean(sum(map(rate, lineup)) for lineup in past))
                lineups[team].append(starters)
            if len(both) == 2:
                changes[match.id] = tuple(both)
            for row in (row for rows in (sides or {}).values() for row in rows):
                created[row['code']] += float(row['expected_goals']) + float(row['expected_assists'])
                minutes[row['code']] += int(row['minutes'])
    return changes


def tuned_lineup_weight(history, expected, changes):
    """Find the weight that explains goals best on the tuning seasons, and its error."""
    rows = [(goals, mean_goals, change) for match in history if match.season in LINEUP_TUNING_SEASONS and match.id in changes
            for goals, mean_goals, change in zip((match.home_goals, match.away_goals), expected[match.id], changes[match.id])]
    weight = 0.0
    for _ in range(NEWTON_STEPS):
        fitted = [mean_goals * exp(weight * change) for _, mean_goals, change in rows]
        curve = sum(value * change ** 2 for value, (_, _, change) in zip(fitted, rows))
        weight += sum((goals - value) * change for value, (goals, _, change) in zip(fitted, rows)) / curve
    return weight, curve ** -0.5


def lineup_check(history, expected, changes):
    pairs = []
    for match in history:
        if match.season == LINEUP_TEST_SEASON and match.id in changes:
            means = expected[match.id]
            with_factor = [value * exp(LINEUP_WEIGHT * change) for value, change in zip(means, changes[match.id])]
            pairs.append((log_loss(means, match), log_loss(with_factor, match)))
    return compare('Lineup: starting chance creators', pairs)


def formation_check(history, expected):
    """Replay matches day by day: a pair of formations is judged only by matches of earlier days."""
    matches = [match for match in history if match.season in FORMATION_SEASONS and match.finished]
    known = dict(zip((match.id for match in matches), fetch_many(match_formations, matches)))
    surplus, count, pairs, seen = defaultdict(float), defaultdict(int), [], 0
    for _, day in groupby(matches, key=lambda match: match.kickoff.date()):
        played = [match for match in day if all(known[match.id])]
        for match in played:
            pair, means = known[match.id], expected[match.id]
            effect = 0 if pair[0] == pair[1] else surplus[pair] / (count[pair] + PRIOR_MATCHES)
            if seen >= FIRST_TEST_MATCHES:
                pairs.append((log_loss(means, match), log_loss(shift(means, effect), match)))
        for match in played:
            home, away = known[match.id]
            extra = match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
            for pair, value in (((home, away), extra), ((away, home), -extra)):
                surplus[pair] += value
                count[pair] += 1
        seen += len(played)
    return compare('Formations: formation matchups from earlier games', pairs)


def correlation(points):
    first, second = zip(*points)
    centre = mean(first), mean(second)
    return mean((a - centre[0]) * (b - centre[1]) for a, b in points) / (pstdev(first) * pstdev(second))


def rating_links():
    """Return how closely the rating of a regular follows his rating of the season before."""
    seasons = {season: season_lines(season) for season in PAST_SEASONS}
    scores = {season: {player: standard_score(line, baselines(lines)) for player, line in lines.items()
                       if line.minutes and line.minutes >= full_season(lines) * REGULAR_PART}
              for season, lines in seasons.items()}
    return [(season, correlation([(scores[season - 1][player], score) for player, score in scores[season].items()
                                  if player in scores[season - 1]])) for season in PAST_SEASONS[1:]]


def recent_weight():
    """Explain the next match by the rating and by the last matches at once, return both weights."""
    total, minutes, rows = defaultdict(float), defaultdict(float), []
    for season in CHANCE_SEASONS:
        lines, recent = season_lines(season), defaultdict(list)
        bases = baselines(lines)
        for store in (total, minutes):
            for player in store:
                store[player] *= SEASON_DECAY
        played = sorted(match_appearances(season).items(), key=lambda item: item[0][0])
        for row in (row for _, sides in played for team in sides.values() for row in team):
            player, spent = row['code'], int(row['minutes'])
            if spent < LEAST_MINUTES or player not in lines:
                continue
            average, deviation = bases[lines[player].position]
            score = (int(row['bps']) * 90 / spent - average) / deviation
            if len(recent[player]) >= RECENT:
                rows.append((total[player] / (minutes[player] + RATING_PRIOR_MINUTES), mean(recent[player][-RECENT:]), score))
            total[player] += spent * score
            minutes[player] += spent
            recent[player].append(score)
    centre = [mean(column) for column in zip(*rows)]
    a, b, y = ([row[index] - centre[index] for row in rows] for index in range(3))
    aa, bb, ab = sum(v * v for v in a), sum(v * v for v in b), sum(v * w for v, w in zip(a, b))
    ay, by = sum(v * w for v, w in zip(a, y)), sum(v * w for v, w in zip(b, y))
    base = aa * bb - ab ** 2
    return (ay * bb - by * ab) / base, (by * aa - ay * ab) / base


def head_to_head_check(history, expected):
    """Correlate the surplus of a pair in earlier meetings with its surplus in the next one."""
    earlier, points = defaultdict(list), []
    for match in history:
        if match.id not in expected or not match.finished:
            continue
        means = expected[match.id]
        extra = match.home_goals - match.away_goals - (means[0] - means[1])
        past = earlier[frozenset((match.home_id, match.away_id))]
        if len(past) >= 3:
            points.append((mean(value if home == match.home_id else -value for home, value in past), extra))
        past.append((match.home_id, extra))
    return len(points), correlation(points), len(points) ** -0.5


def european_form(matches, moment, team_id):
    """Return the average goal difference in recent European matches, close to zero when there are few."""
    played = [match.goals(team_id) for match in matches if is_european(match) and match.kickoff < moment][-EUROPEAN_MATCHES:]
    return sum(max(-LARGEST_WIN, min(LARGEST_WIN, scored - conceded)) for scored, conceded in played) / (len(played) + EUROPEAN_PRIOR)


def is_after_europe(matches, moment):
    past = [match for match in matches if match.kickoff < moment]
    return bool(past) and is_european(past[-1]) and (moment - past[-1].kickoff).total_seconds() < TIRED_DAYS * 86400


def european_checks(history, expected):
    """Correlate European results and a midweek European match with the surplus in the next league match."""
    wanted = sorted({(team, match.season) for match in history for team in (match.home_id, match.away_id)})
    played = dict(zip(wanted, fetch_many(lambda key: [match for match in team_matches(*key) if match.finished], wanted)))
    form, tired = [], []
    for match in history:
        if match.id not in expected or not match.finished:
            continue
        extra = match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
        seasons = [played.get((team, match.season - 1), []) + played[team, match.season] for team in (match.home_id, match.away_id)]
        forms = [european_form(found, match.kickoff, team) for found, team in zip(seasons, (match.home_id, match.away_id))]
        busy = [is_after_europe(found, match.kickoff) for found in seasons]
        if forms[0] != forms[1]:
            form.append((forms[0] - forms[1], extra))
        if busy[0] != busy[1]:
            tired.append((busy[0] - busy[1], extra))
    return [(len(points), correlation(points), len(points) ** -0.5) for points in (form, tired)]


def quality_gaps(history):
    """Return {match id: advantage of the home line-up in quality}, from what was known before the match.

    Key players need ratings of that day, so only the other two parts of the score are replayed.
    """
    matches = [match for match in history if match.season in FORMATION_SEASONS and match.finished]
    starts, played, roles, gaps = defaultdict(Counter), Counter(), defaultdict(Counter), {}
    weights = WEIGHTS['mainness'], WEIGHTS['positions']
    for match, sides in zip(matches, fetch_many(match_rows, matches)):
        found, seen = [], []
        for team, (formation, rows) in zip((match.home_id, match.away_id), sides):
            players, places, key = [player for row in rows for player in row], formation_roles(formation), (team, match.season)
            if len(players) != 11 or len(places) != 11:
                continue
            if played[key] >= LEAST_PLAYED:
                best = dict(starts[key].most_common(11))
                usual = (sum(starts[key][player] for player in players) / sum(best.values())
                         + sum(player in best for player in players) / 11) / 2
                known = [POSITION_VALUES[status] for status in (position_status(place, roles[player])
                                                                for player, place in zip(players, places)) if status in POSITION_VALUES]
                found.append((weights[0] * usual + weights[1] * (mean(known) if known else 1.0)) / sum(weights))
            seen.append((key, players, places))
        if len(found) == 2:
            gaps[match.id] = found[0] - found[1]
        for key, players, places in seen:
            played[key] += 1
            starts[key].update(players)
            for player, place in zip(players, places):
                roles[player][place] += 1
    return gaps


def quality_check(history, expected):
    """Tune the effect of line-up quality on the first season and test it on the newer ones."""
    gaps, weight = quality_gaps(history), 0.0
    rows = [(match, expected[match.id], gaps[match.id]) for match in history if match.id in gaps]
    tuning = [(goals, value, sign * gap) for match, means, gap in rows if match.season == FORMATION_SEASONS[0]
              for goals, value, sign in ((match.home_goals, means[0], 1), (match.away_goals, means[1], -1))]
    for _ in range(NEWTON_STEPS):
        fitted = [value * exp(weight * gap) for _, value, gap in tuning]
        weight += (sum((goals - mu) * gap for mu, (goals, _, gap) in zip(fitted, tuning))
                   / sum(mu * gap ** 2 for mu, (_, _, gap) in zip(fitted, tuning)))
    pairs = [(log_loss(means, match), log_loss((means[0] * exp(weight * gap), means[1] * exp(-weight * gap)), match))
             for match, means, gap in rows if match.season != FORMATION_SEASONS[0]]
    points = [(gap, match.home_goals - match.away_goals - (means[0] - means[1])) for match, means, gap in rows]
    return compare('Lineup quality: regular starters and positions', pairs), (len(points), correlation(points), len(points) ** -0.5)


def coach_checks(history, expected):
    """Correlate two records of the coaches with the surplus of the match: against this club, and overall."""
    matches = [match for match in history if match.season in FORMATION_SEASONS and match.finished]
    rival, overall, by_rival, by_coach = defaultdict(list), defaultdict(list), [], []
    for match, sides in zip(matches, fetch_many(match_sides, matches)):
        home, away = sides['home'][0], sides['away'][0]
        if not home or not away:
            continue
        extra = match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
        known = [rival[home, match.away_id], rival[away, match.home_id]]
        if max(map(len, known)) >= LEAST_AGAINST:
            levels = [mean(values) if len(values) >= LEAST_AGAINST else 0.0 for values in known]
            by_rival.append((levels[0] - levels[1], extra))
        if min(len(overall[home]), len(overall[away])) >= LEAST_COACHED:
            by_coach.append((mean(overall[home]) - mean(overall[away]), extra))
        for coach, opponent, value in ((home, match.away_id, extra), (away, match.home_id, -extra)):
            rival[coach, opponent].append(value)
            overall[coach].append(value)
    return [(len(points), correlation(points), len(points) ** -0.5) for points in (by_rival, by_coach)]


def verdict_table(history, expected):
    rows = []
    for season in VERDICT_SEASONS:
        matches = [match for match in history if match.season == season and match.finished]
        chosen = [(choose(*expected[match.id]), match) for match in matches]
        shares = [mean(test(verdict, match) for verdict, match in chosen) for test in (
            lambda verdict, match: verdict.result == result_of(match.home_goals, match.away_goals),
            lambda verdict, match: verdict.is_over == (match.home_goals + match.away_goals > 2),
            lambda verdict, match: verdict.total == match.home_goals + match.away_goals,
            lambda verdict, match: (verdict.home_goals, verdict.away_goals) == (match.home_goals, match.away_goals))]
        draws = sum(verdict.result == 'draw' for verdict, _ in chosen)
        rows.append((season_name(season), len(matches), *(f'{number(share * 100, 1)}%' for share in shares), draws))
    return table(['Season', 'Matches', 'Winner', 'Over or under 2.5', 'Exact total', 'Exact score',
                  'Draws selected'], rows)


def confidence_table(history, expected):
    groups = defaultdict(list)
    for match in history:
        if match.season in VERDICT_SEASONS and match.finished:
            verdict = choose(*expected[match.id])
            groups[verdict.confidence].append(verdict.result == result_of(match.home_goals, match.away_goals))
    return table(['Confidence', 'Matches', 'Correct winner'],
                 [(name, len(groups[name]), f'{number(mean(groups[name]) * 100, 0)}%') for name in ('low', 'medium', 'high')
                  if groups[name]])


def main():
    history = league_history()
    expected = expected_history(history, SEASONS[1:])
    changes, (quality, quality_link) = lineup_changes(history), quality_check(history, expected)
    print(table(['Factor', 'Matches', 'logloss without', 'logloss with', 'Improvement'],
                [chances_check(history, expected), lineup_check(history, expected, changes), formation_check(history, expected),
                 quality]))
    weight, error = tuned_lineup_weight(history, expected, changes)
    tuning = ', '.join(season_name(season) for season in LINEUP_TUNING_SEASONS)
    print(f'\nLineup weight in seasons {tuning}: {number(weight)} ± {number(error)}, in model {number(LINEUP_WEIGHT)}.')
    links = ', '.join(f'{season_name(season)} — {number(link)}' for season, link in rating_links())
    print(f'Correlation with previous season player rating: {links}.')
    rating, recent = recent_weight()
    print(f'Next match for the player: rating weight {number(rating)}, weight for the last {RECENT} matches {number(recent)}.')
    count, link, error = head_to_head_check(history, expected)
    print(f'Head-to-head games: correlation between past meetings and the next game {number(link)} ± {number(error)}, matches {count}.')
    for title, (count, link, error) in zip(
            ('European results', 'European match within four days of kickoff', 'Lineup quality', 'Coach against this club',
             'Coach contribution beyond club strength'),
            european_checks(history, expected) + [quality_link] + coach_checks(history, expected)):
        print(f'{title}: correlation with Premier League match {number(link)} ± {number(error)}, matches {count}.')
    print()
    print(verdict_table(history, expected), confidence_table(history, expected), sep='\n\n')


if __name__ == '__main__':
    try:
        main()
    except SourceError as error:
        raise SystemExit(f'Source unavailable, validation skipped: {error}')
