"""Per-process sliding windows for the single-worker API."""
from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class Limiter:
    def __init__(self):
        self.windows = OrderedDict()
        self.lock = Lock()

    def check(self, scope, identity, maximum, seconds=60):
        key = (scope, identity)
        with self.lock:
            now = monotonic()
            hits = self.windows.setdefault(key, deque())
            self.windows.move_to_end(key)
            if len(self.windows) > 10000:
                self.windows.popitem(last=False)
            while hits and hits[0] <= now - seconds:
                hits.popleft()
            if len(hits) >= maximum:
                wait = int(hits[0] + seconds - now) + 1
                raise HTTPException(429, "Too many requests. Try again later.",
                                    headers={"Retry-After": str(wait)})
            hits.append(now)


limits = Limiter()


def check_request(request):
    ip = request.client.host if request.client else "unknown"
    limits.check("global", ip, 180)
    path = request.url.path.rstrip("/")
    if path in {"/auth/login", "/auth/signup", "/auth/forgot-password", "/auth/reset-password"}:
        limits.check(path, ip, 10)
    if path == "/learning/generate":
        limits.check("learning", ip, 10)
    if path in {"/upload", "/ask", "/ask/stream"} or path.endswith(("/retry", "/file", "/messages/stream")):
        limits.check("study", ip, 30)
