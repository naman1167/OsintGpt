"""
Intelligent Gemini API Key Manager & Routing Engine.

Provides:
1. Purpose-based routing: dedicated keys for phone, social, orchestrator, and chat.
2. Pool aggregation: comma-separated GEMINI_API_KEYS with round-robin rotation.
3. Automatic 429 failover & cooldown management: keys hitting quota limits are temporarily benched.
4. Backward compatibility: works seamlessly with a single GEMINI_API_KEY.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Literal

from app.config import settings

logger = logging.getLogger(__name__)

KeyPurpose = Literal["phone", "social", "orchestrator", "chat", "general"]


@dataclass
class KeyHealth:
    key: str
    cooldown_until: float = 0.0
    total_requests: int = 0
    successful_requests: int = 0
    rate_limit_hits: int = 0
    last_used_at: float = 0.0
    purposes: set[str] = field(default_factory=set)

    @property
    def is_in_cooldown(self) -> bool:
        return time.time() < self.cooldown_until

    @property
    def remaining_cooldown(self) -> float:
        rem = self.cooldown_until - time.time()
        return max(0.0, rem)

    @property
    def masked(self) -> str:
        if len(self.key) <= 8:
            return "..." + self.key[-3:] if self.key else "empty"
        return f"{self.key[:4]}...{self.key[-4:]}"


class GeminiKeyManager:
    """
    Manages API keys for Gemini operations across different OSINT vectors.
    """

    def __init__(self) -> None:
        self._keys: dict[str, KeyHealth] = {}
        self._purpose_keys: dict[str, str] = {}
        self._round_robin_index: int = 0
        self.reload()

    def reload(self) -> None:
        """
        Loads or reloads keys from the current settings.
        Preserves existing health stats for keys that remain configured.
        """
        old_keys = self._keys
        self._keys = {}
        self._purpose_keys = {}

        # 1. Map dedicated vector keys
        dedicated_map = {
            "phone": getattr(settings, "GEMINI_KEY_PHONE", None),
            "social": getattr(settings, "GEMINI_KEY_SOCIAL", None),
            "orchestrator": getattr(settings, "GEMINI_KEY_ORCHESTRATOR", None),
            "chat": getattr(settings, "GEMINI_KEY_CHAT", None),
        }

        for purpose, raw_key in dedicated_map.items():
            if raw_key and isinstance(raw_key, str) and raw_key.strip():
                k = raw_key.strip()
                self._purpose_keys[purpose] = k
                self._register_key(k, purpose, old_keys)

        # 2. Map pool keys from GEMINI_API_KEYS
        pool_str = getattr(settings, "GEMINI_API_KEYS", None)
        if pool_str and isinstance(pool_str, str):
            for part in pool_str.split(","):
                k = part.strip()
                if k:
                    self._register_key(k, "pool", old_keys)

        # 3. Map default GEMINI_API_KEY as primary/fallback
        default_key = getattr(settings, "GEMINI_API_KEY", None)
        if default_key and isinstance(default_key, str) and default_key.strip():
            k = default_key.strip()
            self._register_key(k, "default", old_keys)

        logger.info(
            f"GeminiKeyManager initialized with {len(self._keys)} unique key(s). "
            f"Dedicated vectors configured: {list(self._purpose_keys.keys())}"
        )

    def _register_key(self, key: str, purpose: str, old_keys: dict[str, KeyHealth]) -> None:
        if key in self._keys:
            self._keys[key].purposes.add(purpose)
            return

        if key in old_keys:
            # Preserve existing health statistics and cooldown
            health = old_keys[key]
            health.purposes.add(purpose)
            self._keys[key] = health
        else:
            self._keys[key] = KeyHealth(key=key, purposes={purpose})

    def get_key(self, purpose: KeyPurpose | str = "chat") -> str | None:
        """
        Retrieves the optimal active Gemini API key for the requested purpose.
        
        Strategy:
        1. If a dedicated key for `purpose` exists and is NOT on cooldown, return it.
        2. Otherwise, select the next available healthy key from the global pool using round-robin.
        3. If all keys are in cooldown, returns the key with the shortest cooldown remaining,
           or None if no keys exist at all.
        """
        if not self._keys:
            return None

        # Step 1: Check dedicated key
        dedicated_key = self._purpose_keys.get(purpose)
        if dedicated_key and dedicated_key in self._keys:
            health = self._keys[dedicated_key]
            if not health.is_in_cooldown:
                health.total_requests += 1
                health.last_used_at = time.time()
                return dedicated_key
            else:
                logger.warning(
                    f"Dedicated key for [{purpose}] ({health.masked}) is cooling down "
                    f"for {health.remaining_cooldown:.1f}s. Falling back to key pool."
                )

        # Step 2: Pool & fallback selection
        all_key_list = list(self._keys.values())
        healthy_keys = [kh for kh in all_key_list if not kh.is_in_cooldown]

        if healthy_keys:
            # Prefer keys explicitly tagged for pool, default, or the requested purpose
            preferred_keys = [
                kh for kh in healthy_keys
                if "pool" in kh.purposes or "default" in kh.purposes or purpose in kh.purposes
            ]
            candidates = preferred_keys if preferred_keys else healthy_keys
            idx = self._round_robin_index % len(candidates)
            self._round_robin_index = (self._round_robin_index + 1) % len(candidates)
            selected = candidates[idx]
            selected.total_requests += 1
            selected.last_used_at = time.time()
            return selected.key

        # Step 3: All keys are on cooldown
        shortest = min(all_key_list, key=lambda kh: kh.cooldown_until)
        logger.warning(
            f"All {len(all_key_list)} Gemini API keys are currently in cooldown! "
            f"Earliest available in {shortest.remaining_cooldown:.1f}s."
        )
        return shortest.key

    def mark_exhausted(self, key: str, cooldown_seconds: float = 60.0) -> None:
        """
        Marks an API key as rate-limited (HTTP 429), putting it into cooldown.
        """
        if not key or key not in self._keys:
            return

        health = self._keys[key]
        health.cooldown_until = time.time() + cooldown_seconds
        health.rate_limit_hits += 1
        logger.warning(
            f"Gemini API key [{health.masked}] hit 429 quota exhaustion. "
            f"Cooling down for {cooldown_seconds:.0f}s (Total 429 hits: {health.rate_limit_hits})."
        )

    def mark_success(self, key: str) -> None:
        """
        Records a successful API call for key telemetry.
        """
        if not key or key not in self._keys:
            return
        health = self._keys[key]
        health.successful_requests += 1

    def get_status(self) -> dict[str, Any]:
        """
        Returns telemetry and status of all configured keys for debugging and UI.
        """
        return {
            "total_keys": len(self._keys),
            "healthy_keys": sum(1 for kh in self._keys.values() if not kh.is_in_cooldown),
            "cooldown_keys": sum(1 for kh in self._keys.values() if kh.is_in_cooldown),
            "dedicated_vectors": {
                p: self._keys[k].masked
                for p, k in self._purpose_keys.items()
                if k in self._keys
            },
            "keys_detail": [
                {
                    "masked": kh.masked,
                    "purposes": list(kh.purposes),
                    "is_in_cooldown": kh.is_in_cooldown,
                    "remaining_cooldown_sec": round(kh.remaining_cooldown, 1),
                    "total_requests": kh.total_requests,
                    "successful_requests": kh.successful_requests,
                    "rate_limit_hits": kh.rate_limit_hits,
                }
                for kh in self._keys.values()
            ],
        }


# Singleton key manager instance
key_manager = GeminiKeyManager()
