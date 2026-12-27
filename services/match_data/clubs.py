"""Clubs of the 2026/27 Premier League. The id is shared by both APIs."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Club:
    slug: str
    id: str
    name: str


CLUBS = tuple(Club(*row) for row in (
    ('arsenal', '3', 'Arsenal'),
    ('aston-villa', '7', 'Aston Villa'),
    ('bournemouth', '91', 'Bournemouth'),
    ('brentford', '94', 'Brentford'),
    ('brighton', '36', 'Brighton'),
    ('chelsea', '8', 'Chelsea'),
    ('coventry-city', '9', 'Coventry City'),
    ('crystal-palace', '31', 'Crystal Palace'),
    ('everton', '11', 'Everton'),
    ('fulham', '54', 'Fulham'),
    ('hull-city', '88', 'Hull City'),
    ('ipswich-town', '40', 'Ipswich Town'),
    ('leeds-united', '2', 'Leeds United'),
    ('liverpool', '14', 'Liverpool'),
    ('manchester-city', '43', 'Manchester City'),
    ('manchester-united', '1', 'Manchester United'),
    ('newcastle-united', '4', 'Newcastle United'),
    ('nottingham-forest', '17', 'Nottingham Forest'),
    ('sunderland', '56', 'Sunderland'),
    ('tottenham-hotspur', '6', 'Tottenham Hotspur'),
))


def find_club(slug):
    for club in CLUBS:
        if club.slug == slug:
            return club
    raise SystemExit(f'Unknown team — {slug}. Available: {", ".join(club.slug for club in CLUBS)}')


def club_name(team_id, fallback):
    return next((club.name for club in CLUBS if club.id == team_id), fallback)
