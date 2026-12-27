# tactics_docs

`python3 -m services.tactics_docs` writes the [formation comparison](../../docs/tactics/formations.md) and the [style comparison](../../docs/tactics/styles.md). The first run is long, about three minutes, because it downloads all Premier League matches for three seasons; after that the cache is used.

- The descriptions in `docs/tactics/schemes` and `docs/tactics/styles` are written by the agent; the code only links to them.
- The thresholds for the tables, meaning how many matches are enough, are constants at the top of `__main__.py`.
