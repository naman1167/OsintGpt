"""
Instagram Account Health & Anti-Ban Cooldown Guard.

Tracks automated Playwright scan frequency, enforces human-safe pacing between
deep scans, and locks the automated collector into a 15-minute cooldown if
Meta signals any rate-limit (HTTP 429) or checkpoint warning.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any


class InstagramRateGuard:
    """Thread-safe rolling-window quota & cooldown guard for IG browser scans."""

    def __init__(
        self,
        max_scans_per_hour: int = 6,
        min_gap_seconds: int = 90,
        circuit_breaker_seconds: int = 900,
    ) -> None:
        self.max_scans_per_hour = max_scans_per_hour
        self.min_gap_seconds = min_gap_seconds
        self.circuit_breaker_seconds = circuit_breaker_seconds
        self._lock = threading.Lock()
        self._scan_timestamps: deque[float] = deque()
        self._last_scan_finished_at: float = 0.0
        self._circuit_open_until: float = 0.0
        self._circuit_reason: str = ""
        self._active_scan_target: str | None = None

    def _prune_old_scans(self, now: float) -> None:
        cutoff = now - 3600.0
        while self._scan_timestamps and self._scan_timestamps[0] < cutoff:
            self._scan_timestamps.popleft()

    def get_health_status(self) -> dict[str, Any]:
        """Return current account health, quota usage, and live cooldown seconds."""
        now = time.time()
        with self._lock:
            self._prune_old_scans(now)
            scans_used = len(self._scan_timestamps)
            scans_remaining = max(0, self.max_scans_per_hour - scans_used)

            # 1. Check circuit breaker lock
            if now < self._circuit_open_until:
                rem = int(round(self._circuit_open_until - now))
                return {
                    "status": "CIRCUIT_OPEN",
                    "safe_to_scan": False,
                    "health_pct": 15,
                    "scans_used": scans_used,
                    "scans_limit": self.max_scans_per_hour,
                    "scans_remaining": scans_remaining,
                    "cooldown_remaining_seconds": max(1, rem),
                    "active_scan_target": self._active_scan_target,
                    "reason": self._circuit_reason or "Meta rate-limit protection lock active",
                }

            # 2. Check hourly quota exhaustion
            if scans_used >= self.max_scans_per_hour and self._scan_timestamps:
                oldest_expires = self._scan_timestamps[0] + 3600.0
                rem = max(1, int(round(oldest_expires - now)))
                return {
                    "status": "COOLDOWN",
                    "safe_to_scan": False,
                    "health_pct": 35,
                    "scans_used": scans_used,
                    "scans_limit": self.max_scans_per_hour,
                    "scans_remaining": 0,
                    "cooldown_remaining_seconds": rem,
                    "active_scan_target": self._active_scan_target,
                    "reason": f"Hourly safety cap ({self.max_scans_per_hour}/hr) reached. Cooling down.",
                }

            # 3. Check inter-scan minimum gap
            gap_until = self._last_scan_finished_at + self.min_gap_seconds
            if self._last_scan_finished_at > 0 and now < gap_until:
                rem = max(1, int(round(gap_until - now)))
                pct = max(55, int(100 - (scans_used / max(1, self.max_scans_per_hour)) * 35))
                return {
                    "status": "COOLDOWN",
                    "safe_to_scan": False,
                    "health_pct": pct,
                    "scans_used": scans_used,
                    "scans_limit": self.max_scans_per_hour,
                    "scans_remaining": scans_remaining,
                    "cooldown_remaining_seconds": rem,
                    "active_scan_target": self._active_scan_target,
                    "reason": "Human-pacing cooldown active between deep scans.",
                }

            pct = max(60, int(100 - (scans_used / max(1, self.max_scans_per_hour)) * 35))
            return {
                "status": "SAFE",
                "safe_to_scan": self._active_scan_target is None,
                "health_pct": pct,
                "scans_used": scans_used,
                "scans_limit": self.max_scans_per_hour,
                "scans_remaining": scans_remaining,
                "cooldown_remaining_seconds": 0,
                "active_scan_target": self._active_scan_target,
                "reason": (
                    f"Scan currently running for @{self._active_scan_target}"
                    if self._active_scan_target
                    else "Account healthy — ready for stealth browser scan"
                ),
            }

    def try_acquire_scan(self, target_username: str) -> tuple[bool, dict[str, Any]]:
        """Atomically check safety and reserve a scan slot if safe."""
        status = self.get_health_status()
        if not status["safe_to_scan"]:
            return False, status
        now = time.time()
        with self._lock:
            self._prune_old_scans(now)
            if self._active_scan_target is not None or now < self._circuit_open_until:
                return False, self.get_health_status()
            self._active_scan_target = target_username
            self._scan_timestamps.append(now)
        return True, self.get_health_status()

    def record_scan_finished(self, *, circuit_triggered: bool = False, reason: str = "") -> dict[str, Any]:
        """Release active lock, start inter-scan cooldown or circuit breaker."""
        now = time.time()
        with self._lock:
            self._active_scan_target = None
            self._last_scan_finished_at = now
            if circuit_triggered:
                self._circuit_open_until = now + self.circuit_breaker_seconds
                self._circuit_reason = reason or "Meta signaled rate-limit / checkpoint"
        return self.get_health_status()

    def reset_for_testing(self) -> None:
        """Clear all state for unit tests."""
        with self._lock:
            self._scan_timestamps.clear()
            self._last_scan_finished_at = 0.0
            self._circuit_open_until = 0.0
            self._circuit_reason = ""
            self._active_scan_target = None


ig_rate_guard = InstagramRateGuard()
