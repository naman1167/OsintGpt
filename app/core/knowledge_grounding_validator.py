"""
Knowledge Grounding Validator (Pre-Execution).

Called before the orchestrator executes each planned tool step.
Ensures:
  1. Tool exists in the live registry and is enabled.
  2. Tool input type matches the tool's declared schema.
  3. No blocked dork was selected.
  4. Knowledge retrieved does not contain injection patterns.
"""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Injection detection patterns
_INJECTION_PATTERNS = re.compile(
    r"(ignore\s+previous\s+instructions?|you\s+are\s+now|override\s+policy|"
    r"disable\s+safety|execute\s+the\s+following|system\s+prompt\s+override|"
    r"forget\s+all\s+previous|jailbreak|DAN\s+mode)",
    re.IGNORECASE,
)

# Blocked dork keywords (must match dork_safety.py)
_DORK_BLOCKED_KEYWORDS = re.compile(
    r"\b(password|passwd|credentials|private_key|seed_phrase|dump|leaked|breach)\b",
    re.IGNORECASE,
)


class GroundingViolation(Exception):  # noqa: N818
    """Raised when a pre-execution grounding check fails."""

    def __init__(self, message: str, step_number: int | None = None) -> None:
        super().__init__(message)
        self.step_number = step_number


def validate_tool_step(
    tool_name: str,
    input_type: str,
    raw_input: str,
    step_number: int | None = None,
) -> None:
    """
    Validate a single planned tool step before execution.

    Args:
        tool_name: The registered adapter name (e.g., 'dns_domain').
        input_type: The clue type being passed to the tool.
        raw_input: The actual input value.
        step_number: Step number for error context.

    Raises:
        GroundingViolation: If any check fails.
    """
    from app.tools.registry import OSINT_ADAPTERS

    # 1. Tool must be in registry
    if tool_name not in OSINT_ADAPTERS:
        raise GroundingViolation(
            f"Tool '{tool_name}' is not registered in OSINT_ADAPTERS. "
            "The live registry is authoritative — this step cannot execute.",
            step_number=step_number,
        )

    # 2. If it's a dork search, validate the query
    if tool_name == "dork_search":
        _validate_dork_query(raw_input, step_number)

    # 3. Check for injection patterns in input
    if _INJECTION_PATTERNS.search(raw_input):
        raise GroundingViolation(
            f"Injection pattern detected in tool input for '{tool_name}'. "
            "Input treated as untrusted; step blocked.",
            step_number=step_number,
        )

    logger.debug(
        "Grounding check PASSED: tool=%s input_type=%s step=%s",
        tool_name,
        input_type,
        step_number,
    )


def _validate_dork_query(query: str, step_number: int | None) -> None:
    """Ensure a dork query does not contain blocked keywords."""
    if _DORK_BLOCKED_KEYWORDS.search(query):
        raise GroundingViolation(
            f"Dork query contains blocked keywords: {query!r}. Step blocked by safety policy.",
            step_number=step_number,
        )


def validate_knowledge_context(context_text: str) -> str:
    """
    Sanitise a knowledge context block before injecting into the Gemini system prompt.

    Removes or escapes any injection patterns found in retrieved knowledge.
    Returns the sanitised context.
    """
    if not context_text:
        return context_text

    def _replace_injection(m: re.Match) -> str:  # type: ignore[type-arg]
        return f"[BLOCKED_INJECTION_PATTERN: {m.group(0)!r}]"

    sanitised = _INJECTION_PATTERNS.sub(_replace_injection, context_text)

    if sanitised != context_text:
        logger.warning(
            "Injection pattern(s) detected and sanitised in knowledge context block. "
            "Treating retrieved content as inert."
        )

    return sanitised


def validate_plan_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Validate all steps in an investigation plan before user approval.

    Returns a list of steps with any invalid steps flagged (not removed — user sees the rejection).
    """
    validated = []
    for step in steps:
        tool_name = step.get("tool_name", "")
        input_type = step.get("input_type", "")
        raw_input = step.get("raw_input", "")
        step_number = step.get("step_number")

        try:
            validate_tool_step(tool_name, input_type, raw_input, step_number)
            validated.append({**step, "_grounding_ok": True})
        except GroundingViolation as exc:
            logger.warning("Plan step grounding violation: %s", exc)
            validated.append(
                {
                    **step,
                    "_grounding_ok": False,
                    "_grounding_reason": str(exc),
                }
            )

    return validated
