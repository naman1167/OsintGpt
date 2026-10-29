"""
Deterministic Branch Validator Engine.

Independent backend validator for AI-proposed investigation branches.
Validates trigger evidence existence, input entity presence, tool capabilities,
SSRF safety policies, sensitive data rules, cycle prevention, and budget limits.

STRICT RULE: LLM proposes. Code validates. Existing orchestrator executes.
"""

from sqlalchemy.orm import Session

from app.config import settings
from app.core.gemini_tools import validate_gemini_tool_call
from app.core.sensitive_data_policy import validate_sensitive_input
from app.core.ssrf import is_safe_url
from app.models import Evidence, TargetInput
from app.schemas import BranchProposal
from app.tools.registry import get_osint_tool_provider


def validate_branch_proposal(
    db: Session,
    case_id: int,
    proposal: BranchProposal,
    current_depth: int = 1,
    executed_history: set[tuple[str, str]] | None = None,
) -> tuple[bool, str | None]:
    """
    Validates a branch proposal against strict deterministic backend safety rules.
    Returns (is_valid, rejection_reason).
    """
    executed_history = executed_history or set()

    # 1. Depth limit check
    max_depth = getattr(settings, "MAX_INVESTIGATION_DEPTH", 5)
    if current_depth > max_depth:
        return False, f"Investigation depth limit ({max_depth}) exceeded."

    # 2. Trigger evidence validity check
    if not proposal.trigger_evidence_ids:
        return False, "Rejection: No trigger evidence IDs provided in proposal."

    case_evidences = (
        db.query(Evidence)
        .filter(
            Evidence.case_id == case_id,
            Evidence.id.in_(proposal.trigger_evidence_ids),
        )
        .all()
    )

    if len(case_evidences) != len(set(proposal.trigger_evidence_ids)):
        return (
            False,
            f"Rejection: One or more trigger evidence IDs {proposal.trigger_evidence_ids} do not exist for case #{case_id}.",
        )

    # 3. Input entity grounding check
    # The input_value MUST exist in trigger evidence (or in initial target inputs for the case)
    in_val_lower = proposal.input_value.strip().lower()
    if not in_val_lower:
        return False, "Rejection: Empty input value."

    grounded = False
    for ev in case_evidences:
        searchable_fields = [
            ev.raw_value or "",
            ev.normalized_value or "",
            ev.snippet_or_excerpt or "",
            ev.source_url or "",
            ev.title or "",
        ]
        if any(in_val_lower in field.lower() for field in searchable_fields):
            grounded = True
            break

    if not grounded:
        # Check initial target inputs as fallback grounding
        target_inputs = db.query(TargetInput).filter(TargetInput.case_id == case_id).all()
        for ti in target_inputs:
            if in_val_lower in ti.original_value.lower() or in_val_lower in ti.normalized_value.lower():
                grounded = True
                break

    if not grounded:
        return (
            False,
            f"Rejection: Proposed entity input '{proposal.input_value}' is not grounded in trigger evidence {proposal.trigger_evidence_ids}.",
        )

    # 4. Sensitive data check (reject passwords, OTPs, tokens)
    sens_res = validate_sensitive_input(proposal.input_value)
    if sens_res.is_sensitive:
        return False, f"Rejection: Sensitive input rejected - {sens_res.reason}"


    # 5. Tool availability & capability check
    if not validate_gemini_tool_call(proposal.action):
        return False, f"Rejection: Tool '{proposal.action}' is not registered, enabled, or executable."

    provider = get_osint_tool_provider(proposal.action)
    if not provider:
        return False, f"Rejection: Provider adapter for '{proposal.action}' is unavailable."

    meta = provider.metadata
    if proposal.input_type not in meta.supported_inputs and "all" not in meta.supported_inputs:
        return (
            False,
            f"Rejection: Tool '{proposal.action}' does not accept input type '{proposal.input_type}'. Supported: {meta.supported_inputs}",
        )

    # 6. SSRF / Unsafe URL safety check
    if proposal.input_type in ("url", "domain", "ip"):
        if proposal.input_type == "url" and not is_safe_url(proposal.input_value):
            return False, f"Rejection: SSRF safety violation for target URL '{proposal.input_value}'."

    # 7. Cycle & Duplicate action prevention check
    history_key = (proposal.input_value.strip().lower(), proposal.action.strip().lower())
    if history_key in executed_history:
        return (
            False,
            f"Rejection: Duplicate branch cycle detected. Action '{proposal.action}' on '{proposal.input_value}' was already executed.",
        )

    return True, None
