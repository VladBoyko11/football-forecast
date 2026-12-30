"""Keep results of heavy readers in memory for one process, never on disk, so that they cannot outlive the responses."""
from functools import lru_cache, wraps

_memories = []


def remembered(function):
    """Keep results of a reader until the saved responses change."""
    memory = lru_cache(maxsize=None)(function)
    _memories.append(memory)

    @wraps(function)
    def reader(*arguments):
        return memory(*arguments)
    return reader


def forget():
    """Drop remembered results after a refresh or a save."""
    for memory in _memories:
        memory.cache_clear()
