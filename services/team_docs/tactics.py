"""Formations and style of the team: tactics.md."""
from collections import Counter, defaultdict
from statistics import mean

from services.match_data.analysis import record
from services.match_data.markdown import mean as average, number, table
from services.match_data.matches import CURRENT_SEASON, all_match_stats, league_history, season_name, team_matches
from services.match_data.squads import match_lineup
from services.match_data.source import ROOT, fetch_many
from services.model.formations import FORMATION_SEASONS
from services.model.styles import METRICS, TRAITS, league_styles

UNKNOWN = 'unknown'


def scheme_link(formation):
    """Link a formation to its description when there is one."""
    file = ROOT / 'docs' / 'tactics' / 'schemes' / f'{formation}.md'
    return f'[{formation}](../../tactics/schemes/{formation}.md)' if file.exists() else formation or UNKNOWN


def trait_link(trait):
    return f'[{trait.title.lower()}](../../tactics/styles/{trait.slug}.md)'


def group_row(title, matches, team_id, stats):
    total = record(matches, team_id, stats)
    return (title, total.played, f'{total.won}-{total.drawn}-{total.lost}', f'{total.scored}:{total.conceded}',
            number(total.points_per_match), f'{number(average(total.expected_for))} : {number(average(total.expected_against))}')


def formation_table(title, groups, team_id, stats):
    ordered = sorted(groups.items(), key=lambda item: -len(item[1]))
    return table([title, 'Matches', 'W-D-L', 'Goals', 'Points per match', 'xG : xG against'],
                 [group_row(scheme_link(formation), matches, team_id, stats) for formation, matches in ordered])


def season_formations(team_id, seasons):
    rows = []
    for season in seasons:
        matches = [match for match in team_matches(team_id, season) if match.finished and match.is_league]
        used = Counter(lineup.formation for lineup in fetch_many(lambda match: match_lineup(match, team_id), matches))
        schemes = ', '.join(f'{scheme_link(formation)} — {count}' for formation, count in used.most_common())
        rows.append((season_name(season), schemes or 'no data'))
    return table(['Premier League season', 'Formations and match counts'], rows)


def profile_table(styles, team_id):
    own, rows = styles[team_id], []
    for key, metric in METRICS.items():
        usual = mean(style.values[key] for style in styles.values())
        rows.append((metric.title, number(own.values[key], metric.digits), number(usual, metric.digits), own.ranks[key]))
    return table(['Metric per match', 'Team', 'Premier League average', 'Rank out of 20'], rows)


def rivals_table(styles, matches, team_id, stats):
    """Split league results by the tactics in which the rivals lead."""
    league = [match for match in matches if match.is_league]
    rows = []
    for trait in TRAITS:
        played = [match for match in league if styles[match.opponent_id(team_id)].has(trait)]
        if played:
            rows.append(group_row(trait_link(trait), played, team_id, stats))
    return table(['Opponent strength', 'Matches', 'W-D-L', 'Goals', 'Points per match', 'xG : xG against'], rows)


def render(club):
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished]
    stats, styles = all_match_stats(matches), league_styles(league_history())[CURRENT_SEASON]
    own, rival = defaultdict(list), defaultdict(list)
    sides = fetch_many(lambda match: (match_lineup(match, club.id), match_lineup(match, match.opponent_id(club.id))), matches)
    for match, (lineup, other) in zip(matches, sides):
        own[lineup.formation].append(match)
        rival[other.formation].append(match)
    traits = [trait for trait in TRAITS if styles[club.id].has(trait)]
    main = max(own, key=lambda formation: len(own[formation]))
    return f'''Main formation — {scheme_link(main)}, {len(own[main])} of {len(matches)} matches. Top-six Premier League styles for this team: {', '.join(trait_link(trait) for trait in traits) or 'none'}. Comparing styles — in [style comparison](../../tactics/styles.md) and [formation comparison](../../tactics/formations.md).

## Team formations

All official matches this season {season_name(CURRENT_SEASON)}.

{formation_table('Formation', own, club.id, stats)}

{season_formations(club.id, FORMATION_SEASONS)}

## Against opposing formations

All official matches this season {season_name(CURRENT_SEASON)}. Fewer than five matches cannot establish a pattern.

{formation_table('Opponent formation', rival, club.id, stats)}

## Style of play

Premier League, season {season_name(CURRENT_SEASON)}. First place — highest value, for xG against — lowest.

{profile_table(styles, club.id)}

## Against opposing styles

Premier League, season {season_name(CURRENT_SEASON)}. An opponent is strong in a style when ranked in the top six for it. A team can appear in multiple rows.

{rivals_table(styles, matches, club.id, stats)}
'''
