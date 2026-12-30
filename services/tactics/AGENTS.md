# tactics

`python3 -m services.tactics` calculates the comparisons from saved matches and writes [formations.md](../../docs/tactics/formations.md) and [styles.md](../../docs/tactics/styles.md) with their date. Run it about every five rounds, after a refresh.

- The descriptions of formations and styles next to these files are written by hand. How to use both together is in the [guide](../../docs/tactics/README.md#who-has-the-advantage).
- The thresholds for the tables, meaning how many matches are enough, are constants at the top of `__main__.py`.
