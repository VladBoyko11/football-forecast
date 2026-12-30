# Team texts

What agents wrote about the 20 Premier League clubs of 2026/27, only what [stays true between matches](../rules/data.md#what-is-stored). News, absences and morale are looked up before every forecast and not stored here. Only the latest version is here, older ones are in git history once committed.

| File | What it holds | Written by |
|---|---|---|
| `profile.md` | Who the team is, how it plays, strengths, weaknesses, the long-term picture | [team analyst](../../services/forecast/agents/team-analyst.md) |
| `coach.json` | The coach's career, formations and style with links | [coach analyst](../../services/forecast/agents/coach-analyst.md) |

Pages with numbers are not files, because every match makes them old. Print them: `python3 -m services.teams <team> <page>`, the list is in the [rule](../rules/team-docs.md#pages). They include the coach text.

Never edit these files by hand. Write a draft and [save it](../rules/team-docs.md#saving-a-text), so it is checked first.

| Club | Folder | Profile | Coach |
|---|---|---|---|
| Arsenal | `arsenal` | [profile](arsenal/profile.md) | [coach](arsenal/coach.json) |
| Aston Villa | `aston-villa` | [profile](aston-villa/profile.md) | [coach](aston-villa/coach.json) |
| Bournemouth | `bournemouth` | [profile](bournemouth/profile.md) | [coach](bournemouth/coach.json) |
| Brentford | `brentford` | [profile](brentford/profile.md) | [coach](brentford/coach.json) |
| Brighton | `brighton` | [profile](brighton/profile.md) | [coach](brighton/coach.json) |
| Chelsea | `chelsea` | [profile](chelsea/profile.md) | [coach](chelsea/coach.json) |
| Coventry City | `coventry-city` | [profile](coventry-city/profile.md) | [coach](coventry-city/coach.json) |
| Crystal Palace | `crystal-palace` | [profile](crystal-palace/profile.md) | [coach](crystal-palace/coach.json) |
| Everton | `everton` | [profile](everton/profile.md) | [coach](everton/coach.json) |
| Fulham | `fulham` | [profile](fulham/profile.md) | [coach](fulham/coach.json) |
| Hull City | `hull-city` | [profile](hull-city/profile.md) | [coach](hull-city/coach.json) |
| Ipswich Town | `ipswich-town` | [profile](ipswich-town/profile.md) | [coach](ipswich-town/coach.json) |
| Leeds United | `leeds-united` | [profile](leeds-united/profile.md) | [coach](leeds-united/coach.json) |
| Liverpool | `liverpool` | [profile](liverpool/profile.md) | [coach](liverpool/coach.json) |
| Manchester City | `manchester-city` | [profile](manchester-city/profile.md) | [coach](manchester-city/coach.json) |
| Manchester United | `manchester-united` | [profile](manchester-united/profile.md) | [coach](manchester-united/coach.json) |
| Newcastle United | `newcastle-united` | [profile](newcastle-united/profile.md) | [coach](newcastle-united/coach.json) |
| Nottingham Forest | `nottingham-forest` | [profile](nottingham-forest/profile.md) | [coach](nottingham-forest/coach.json) |
| Sunderland | `sunderland` | [profile](sunderland/profile.md) | [coach](sunderland/coach.json) |
| Tottenham Hotspur | `tottenham-hotspur` | [profile](tottenham-hotspur/profile.md) | [coach](tottenham-hotspur/coach.json) |
