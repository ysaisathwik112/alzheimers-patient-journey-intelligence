"""In-memory sign-in limiter for a single process. Restarting clears it."""
import threading, time

WINDOW, PER_ACCOUNT, PER_ADDRESS = 900, 5, 50
now = time.monotonic
_hits: dict[tuple, list[float]] = {}
_lock = threading.Lock()

def attempt(address: str, username: str) -> int:
    """Reserve an attempt before the password check. Returns 0, or seconds to wait."""
    keys = [((address, username.casefold()), PER_ACCOUNT), ((address,), PER_ADDRESS)]
    with _lock:
        t = now()
        for key in list(_hits):
            _hits[key] = [x for x in _hits[key] if t - x < WINDOW]
            if not _hits[key]:
                del _hits[key]
        waits = [int(_hits[k][0] + WINDOW - t) + 1 for k, limit in keys if len(_hits.get(k, [])) >= limit]
        if waits:
            return max(waits)
        for k, _ in keys:
            _hits.setdefault(k, []).append(t)
        return 0

def succeeded(address: str, username: str) -> None:
    with _lock:
        _hits.pop((address, username.casefold()), None)
        if _hits.get((address,)):
            _hits[(address,)].pop()

def reset() -> None:
    with _lock:
        _hits.clear()
