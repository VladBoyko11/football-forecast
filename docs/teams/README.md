# Team texts

What agents wrote about the 20 Premier League clubs of 2026/27. Only the latest version is here, older ones are in git history once committed.

| File | What it holds | Written by |
|---|---|---|
| `profile.md` | Who the team is and what to expect | [team analyst](../../services/forecast/agents/team-analyst.md) |
| `coach.json` | The coach's career, formations and style with links | [coach analyst](../../services/forecast/agents/coach-analyst.md) |
| `morale.json` | The latest review of recent and earlier events | [morale analyst](../../services/forecast/agents/morale-analyst.md) |
| `news.json` | Every story ever saved, the newest first | the code, when a morale review is saved |

Pages with numbers are not files, because every match makes them old. Print them: `python3 -m services.teams <team> <page>`, the list is in the [rule](../rules/team-docs.md#pages). They include the coach and morale texts.

Never edit these files by hand. Write a draft and [save it](../rules/team-docs.md#saving-a-text), so it is checked first. To search the news: `python3 -m services.context.news <team> --search "words"`.

| Club | Folder | Profile | Coach | Morale | News |
|---|---|---|---|---|---|
| Arsenal | `arsenal` | [profile](arsenal/profile.md) | [coach](arsenal/coach.json) | [morale](arsenal/morale.json) | [news](arsenal/news.json) |
| Aston Villa | `aston-villa` | [profile](aston-villa/profile.md) | [coach](aston-villa/coach.json) | [morale](aston-villa/morale.json) | [news](aston-villa/news.json) |
| Bournemouth | `bournemouth` | [profile](bournemouth/profile.md) | [coach](bournemouth/coach.json) | [morale](bournemouth/morale.json) | [news](bournemouth/news.json) |
| Brentford | `brentford` | [profile](brentford/profile.md) | [coach](brentford/coach.json) | [morale](brentford/morale.json) | [news](brentford/news.json) |
| Brighton | `brighton` | [profile](brighton/profile.md) | [coach](brighton/coach.json) | [morale](brighton/morale.json) | [news](brighton/news.json) |
| Chelsea | `chelsea` | [profile](chelsea/profile.md) | [coach](chelsea/coach.json) | [morale](chelsea/morale.json) | [news](chelsea/news.json) |
| Coventry City | `coventry-city` | [profile](coventry-city/profile.md) | [coach](coventry-city/coach.json) | [morale](coventry-city/morale.json) | [news](coventry-city/news.json) |
| Crystal Palace | `crystal-palace` | [profile](crystal-palace/profile.md) | [coach](crystal-palace/coach.json) | [morale](crystal-palace/morale.json) | [news](crystal-palace/news.json) |
| Everton | `everton` | [profile](everton/profile.md) | [coach](everton/coach.json) | [morale](everton/morale.json) | [news](everton/news.json) |
| Fulham | `fulham` | [profile](fulham/profile.md) | [coach](fulham/coach.json) | [morale](fulham/morale.json) | [news](fulham/news.json) |
| Hull City | `hull-city` | [profile](hull-city/profile.md) | [coach](hull-city/coach.json) | [morale](hull-city/morale.json) | [news](hull-city/news.json) |
| Ipswich Town | `ipswich-town` | [profile](ipswich-town/profile.md) | [coach](ipswich-town/coach.json) | [morale](ipswich-town/morale.json) | [news](ipswich-town/news.json) |
| Leeds United | `leeds-united` | [profile](leeds-united/profile.md) | [coach](leeds-united/coach.json) | [morale](leeds-united/morale.json) | [news](leeds-united/news.json) |
| Liverpool | `liverpool` | [profile](liverpool/profile.md) | [coach](liverpool/coach.json) | [morale](liverpool/morale.json) | [news](liverpool/news.json) |
| Manchester City | `manchester-city` | [profile](manchester-city/profile.md) | [coach](manchester-city/coach.json) | [morale](manchester-city/morale.json) | [news](manchester-city/news.json) |
| Manchester United | `manchester-united` | [profile](manchester-united/profile.md) | [coach](manchester-united/coach.json) | [morale](manchester-united/morale.json) | [news](manchester-united/news.json) |
| Newcastle United | `newcastle-united` | [profile](newcastle-united/profile.md) | [coach](newcastle-united/coach.json) | [morale](newcastle-united/morale.json) | [news](newcastle-united/news.json) |
| Nottingham Forest | `nottingham-forest` | [profile](nottingham-forest/profile.md) | [coach](nottingham-forest/coach.json) | [morale](nottingham-forest/morale.json) | [news](nottingham-forest/news.json) |
| Sunderland | `sunderland` | [profile](sunderland/profile.md) | [coach](sunderland/coach.json) | [morale](sunderland/morale.json) | [news](sunderland/news.json) |
| Tottenham Hotspur | `tottenham-hotspur` | [profile](tottenham-hotspur/profile.md) | [coach](tottenham-hotspur/coach.json) | [morale](tottenham-hotspur/morale.json) | [news](tottenham-hotspur/news.json) |
