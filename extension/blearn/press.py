"""One press of Check my work: what several rules need of a scene is worked out only once.

A lesson runs up to twenty rules on one model, and a sculpt has hundreds of thousands of faces. So a mesh that a rule
opened stays open for the next one, and so does what was counted from it. Rules only read, so nothing can change in
between. Outside a press nothing is kept, because the scene can be another one the next moment.
"""

import functools
from contextlib import ExitStack, contextmanager


class _Press:
    def __init__(self):
        self.stack = ExitStack()
        self.found = {}


_now: _Press | None = None


@contextmanager
def one_press():
    """All that runs in here looks at the same scene. One press inside another is a part of it."""
    global _now
    if _now:
        yield
        return
    _now = _Press()
    try:
        with _now.stack:
            yield
    finally:
        _now = None


def _once(work, given: tuple, make):
    # A mesh or a table is known by which one it is. It is kept too, so no other one can get its number.
    key = work, *(one if isinstance(one, (str, int, float)) else id(one) for one in given)
    if key not in _now.found:
        _now.found[key] = make(), given
    return _now.found[key][0]


def kept(work):
    """A function that is worked out once in a press for the same arguments. Nobody may change what it returns."""

    @functools.wraps(work)
    def found(*given):
        return _once(work, given, lambda: work(*given)) if _now else work(*given)

    return found


def kept_open(opener):
    """The same for a `with`, such as `_open_mesh`: what it opens is closed at the end of the press."""

    @contextmanager
    @functools.wraps(opener)
    def opened(*given):
        if _now:
            yield _once(opener, given, lambda: _now.stack.enter_context(contextmanager(opener)(*given)))
        else:
            with contextmanager(opener)(*given) as found:
                yield found

    return opened
