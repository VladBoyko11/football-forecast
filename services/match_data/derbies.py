"""Local and old rivalries of the present clubs. The list is written by hand and changes only with the clubs of the league."""
RIVALRIES = {
    ('arsenal', 'tottenham-hotspur'): 'North London derby',
    ('everton', 'liverpool'): 'Merseyside derby',
    ('manchester-city', 'manchester-united'): 'Manchester derby',
    ('newcastle-united', 'sunderland'): 'Tyne–Wear derby',
    ('liverpool', 'manchester-united'): 'North West rivalry',
    ('leeds-united', 'manchester-united'): 'Roses rivalry',
    ('hull-city', 'leeds-united'): 'Yorkshire derby',
    ('brighton', 'crystal-palace'): 'A23 rivalry',
    ('chelsea', 'fulham'): 'West London derby',
    ('brentford', 'fulham'): 'West London derby',
    ('brentford', 'chelsea'): 'West London derby',
    ('aston-villa', 'coventry-city'): 'West Midlands derby',
}
LONDON = ('arsenal', 'brentford', 'chelsea', 'crystal-palace', 'fulham', 'tottenham-hotspur')


def derby_name(home, away):
    """Return the name of the rivalry of two clubs, None for an ordinary match."""
    pair = tuple(sorted((home.slug, away.slug)))
    return RIVALRIES.get(pair) or ('London derby' if all(slug in LONDON for slug in pair) else None)
