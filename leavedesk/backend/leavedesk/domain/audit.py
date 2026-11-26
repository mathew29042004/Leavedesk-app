import functools
import logging
import time
from contextlib import contextmanager

logger = logging.getLogger("leavedesk.audit")


@contextmanager
def timed(name):
    """Logs how long the block took and whether it worked."""
    start = time.perf_counter()
    result = "ok"
    try:
        yield
    except Exception as exc:
        result = f"failed: {type(exc).__name__}"
        raise
    finally:
        ms = (time.perf_counter() - start) * 1000
        logger.info("%s %s (%.1f ms)", name, result, ms)


def audit(func):
    # the arguments are not logged: the reason can be about health
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with timed(func.__name__):
            return func(*args, **kwargs)

    return wrapper
