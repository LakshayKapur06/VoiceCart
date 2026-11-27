"""Portable client-only resource measurements; unavailable counters stay null."""

import time


def peak_rss():
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def cpu_seconds():
    return time.process_time()
