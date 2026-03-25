"""
Async circuit breaker pattern.

States:
- CLOSED: requests flow through, failures counted
- OPEN: requests rejected immediately with CircuitOpenError
- HALF_OPEN: one probe request allowed, success closes, failure re-opens

Spec ref: Section 16 M5 — OpenAlgo circuit breaker
- failure_threshold=3, recovery_timeout=30s, window=10s
"""
import time
from typing import Any, Callable, Coroutine


class CircuitOpenError(Exception):
    """Raised when circuit is open and calls are rejected."""

    def __init__(self, retry_after: float):
        self.retry_after = retry_after
        super().__init__(f"Circuit open. Retry after {retry_after:.1f}s")


class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        window: float = 10.0,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.window = window

        self._state: str = "closed"
        self._failure_times: list[float] = []
        self._opened_at: float = 0.0
        self._half_open_in_flight: bool = False

    @property
    def state(self) -> str:
        if self._state == "open":
            elapsed = time.monotonic() - self._opened_at
            if elapsed >= self.recovery_timeout:
                return "half_open"
        return self._state

    async def call(
        self, func: Callable[..., Coroutine], *args: Any, **kwargs: Any
    ) -> Any:
        current_state = self.state

        if current_state == "open":
            retry_after = self.recovery_timeout - (
                time.monotonic() - self._opened_at
            )
            raise CircuitOpenError(retry_after=max(0, retry_after))

        if current_state == "half_open":
            if self._half_open_in_flight:
                raise CircuitOpenError(retry_after=1.0)
            self._half_open_in_flight = True

        try:
            result = await func(*args, **kwargs)
            # Success
            self._on_success()
            return result
        except CircuitOpenError:
            raise
        except Exception:
            self._on_failure()
            raise

    def _on_success(self) -> None:
        self._state = "closed"
        self._failure_times.clear()
        self._half_open_in_flight = False

    def _on_failure(self) -> None:
        now = time.monotonic()
        self._half_open_in_flight = False

        if self._state == "half_open":
            # Probe failed, re-open
            self._state = "open"
            self._opened_at = now
            return

        # Prune old failures outside the window
        self._failure_times = [
            t for t in self._failure_times if now - t < self.window
        ]
        self._failure_times.append(now)

        if len(self._failure_times) >= self.failure_threshold:
            self._state = "open"
            self._opened_at = now

    def reset(self) -> None:
        """Manually reset the circuit breaker to closed state."""
        self._state = "closed"
        self._failure_times.clear()
        self._half_open_in_flight = False
