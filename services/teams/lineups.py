"""Every line-up of the season and the lines inside them: lineups.md."""
from services.match_data.analysis import VENUE_NAMES, lineup_changes, player_seasons, record, result_letter
from services.match_data.lineup_text import by_rows
from services.match_data.lines import ATTACK, DEFENCE, HOLDING, centre_backs, line_players, line_uses
from services.match_data.markdown import MISSING, day, mean, number, percent, score, table
from services.match_data.matches import CURRENT_SEASON, all_match_stats, season_name, team_matches
from services.match_data.squads import departed, team_lineups
from services.match_data.positions import familiar_roles, role_starts
from services.model.lineup_quality import key_players, main_formation, main_lineup
from services.model.ratings import league_ratings

SHOWN = 8


def use_row(use, total, team_id, stats):
    result = record(use.matches, team_id, stats)
    league = sum(match.is_league for match in use.matches)
    return (use.names, result.played, percent(result.played / total), league, f'{result.won}-{result.drawn}-{result.lost}',
            number(result.points_per_match), number(result.conceded / result.played), result.clean_sheets,
            number(mean(result.expected_against)), day(use.matches[-1].kickoff))


def uses_table(title, uses, total, team_id, stats, shown_count=SHOWN):
    """Show the most used lines and say how many rare ones are left out."""
    shown = table([title, 'Matches', 'Share', 'Premier League games', 'W-D-L', 'Points per match', 'Conceded per match', 'Clean sheets',
                   'xG against', 'Last used'], [use_row(use, total, team_id, stats) for use in uses[:shown_count]])
    rest = uses[shown_count:]
    return shown + (f'\n\nLess frequent combinations — {len(rest)}, matches using them — {sum(len(use.matches) for use in rest)}.' if rest else '')


def main_line_text(uses, total):
    first = uses[0]
    latest = max(uses, key=lambda use: use.matches[-1].kickoff)
    text = f'Most frequent — **{first.names}**, {len(first.matches)} of {total} matches ({percent(len(first.matches) / total)}).'
    if latest is first:
        return f'{text} It also started the last match. Distinct units this season — {len(uses)}.'
    return (f'{text} A different unit started last time: {latest.names}, matches with it — {len(latest.matches)}. '
            f'Distinct units this season — {len(uses)}.')


def main_table(slots, total):
    return table(['Role', 'Player', 'Starts in role', 'Season starts', 'Share', 'Appearances incl. substitutions', 'Minutes',
                  'Alternative, starts in role'],
                 [(slot.role, slot.name, slot.role_starts, slot.starts, percent(slot.starts / total), slot.appearances, slot.minutes,
                   slot.backup) for slot in slots])


def others_table(lineups, slots, gone, total):
    """List everyone else, so that the matches of each player are in one place."""
    main, roles = {slot.player_id for slot in slots}, role_starts(lineups)
    others = sorted((player for player_id, player in player_seasons(lineups).items() if player_id not in main and player_id not in gone),
                    key=lambda player: (-player.starts, -player.minutes))
    return table(['Player', 'Regular roles this season', 'Season starts', 'Share', 'Appearances incl. substitutions', 'Minutes'],
                 [(player.name, ', '.join(familiar_roles(roles[player.player_id])) if player.player_id in roles else MISSING,
                   player.starts, percent(player.starts / total), player.appearances, player.minutes) for player in others])


def key_table(keys, total):
    return table(['Player', 'Starts', 'Why key'],
                 [(key.name, f'{key.starts}/{total}', '; '.join(key.reasons)) for key in keys])


def unknown_formation_text(lineups):
    """Warn that lines and roles rest on fewer matches than starts do. Empty when every formation is known."""
    unknown = sum(not lineup.formation for lineup in lineups)
    return (f' Matches without formation data ({unknown}) count for starts, minutes and changes. Their positions, roles and units are excluded and '
            'those lineups are shown by position group.') if unknown else ''


def season_table(matches, lineups, team_id):
    changes = [MISSING] + lineup_changes(lineups)
    rows = [(day(match.kickoff), match.competition, f'{match.opponent(team_id)}, {VENUE_NAMES[match.venue(team_id)]}',
             f'{result_letter(match, team_id)} {score(match)}', lineup.formation or MISSING, by_rows(lineup), change)
            for match, lineup, change in zip(matches, lineups, changes)]
    return table(['Date', 'Competition', 'Opponent', 'Score', 'Formation', 'Starting XI', 'Changes'], rows[::-1])


def render(club):
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished]
    if not matches:
        raise SystemExit(f'{club.name}: no completed matches this season, too early to assess lineups')
    lineups, stats, total = team_lineups(matches, club.id), all_match_stats(matches), len(matches)

    def uses(pick):
        return line_uses(matches, lineups, pick)

    gone = departed(club.id)
    slots = main_lineup(lineups, gone)
    keys = key_players(lineups, [rating for rating in league_ratings() if rating.team_id == club.id], gone)
    defence, centres = uses(lambda lineup: line_players(lineup, DEFENCE)), uses(centre_backs)
    return f'''All official matches this season {season_name(CURRENT_SEASON)}, {total}. Unit — the same starting players, even if they swapped positions. Goals conceded count for the full match, including after substitutions. Three or four games are insufficient evidence of a stronger unit. Score — home : away.{unknown_formation_text(lineups)}

## Regular lineup

Most frequent formation — {main_formation(lineups)}. The eleven most frequent starters each occupy a single role they played this season. A player used on both wings may occupy the less common one. Departed players are excluded. Injured players remain eligible. This lineup is used to [assess the quality](docs/rules/lineups.md#lineup-quality) of the published starting XI.

{main_table(slots, total)}

### Other players

{others_table(lineups, slots, gone, total)}

## Key players

A key player meets at least two of four criteria. The thresholds are 60% of starts, a top-five team[rating](team:{club.slug}/ratings#player-ratings), top three by xG+xA, top three by minutes. Players with less than a quarter of the season minutes are excluded.

{key_table(keys, total)}

## Defensive line

{main_line_text(defence, total)}

{uses_table('Defenders', defence, total, club.id, stats, len(defence))}

## Central defence

{uses_table('Centre-backs', centres, total, club.id, stats, len(centres))}

## Holding midfield

Line in front of defence: two in 4-2-3-1, one in 4-1-4-1, three in 4-3-3 and 4-3-2-1, four including wide players in 3-4-2-1.

{uses_table('Players', uses(lambda lineup: line_players(lineup, HOLDING)), total, club.id, stats)}

## Attack

All players ahead of the holding midfield.

{uses_table('Players', uses(lambda lineup: line_players(lineup, ATTACK)), total, club.id, stats)}

## All lineups this season

Season average {number(mean(lineup_changes(lineups)), 1)} changes between games.

{season_table(matches, lineups, club.id)}
'''
