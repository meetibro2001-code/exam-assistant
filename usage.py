import threading
from datetime import datetime, timezone


class DailyBudget:
    """Counts how many AI requests were used today (UTC). Shared by all visitors."""

    def __init__(self, limit, now=None):
        self.limit = int(limit)
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._day = None
        self._used = 0
        self._lock = threading.Lock()   # several visitors can arrive at the same moment

    def _new_day_check(self):
        today = self._now().date()
        if today != self._day:
            self._day = today
            self._used = 0

    def take(self):
        """Use one request. Returns False if today's limit is already used up."""
        with self._lock:
            self._new_day_check()
            if self._used >= self.limit:
                return False
            self._used += 1
            return True

    def refund(self):
        """Give a request back (used when the AI call failed)."""
        with self._lock:
            self._new_day_check()
            if self._used > 0:
                self._used -= 1

    def left(self):
        with self._lock:
            self._new_day_check()
            return max(0, self.limit - self._used)