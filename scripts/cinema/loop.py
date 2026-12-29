"""Where a loop begins.

The first picture of a film is what a reader sees while the file loads, and the only one where moving pictures are
switched off.  A scene that starts from an empty page therefore begins its loop at a full one.
"""
from .kit import Film


def begin_at(film: Film, start: float) -> Film:
    return Film(lambda pen, t: film.draw(pen, (t + start) % film.seconds), film.seconds, film.h)
