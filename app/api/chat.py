"""
Chat & Conversational OSINT Investigation API Endpoints.

Provides conversational interaction, clue extraction, one-time plan approval,
status polling, file attachment, export, and stop endpoints.

Persistence: conversation state is stored via the repository layer.
             MongoDB is used when available; the in-memory dict fallback
             is used for tests and local development without MongoDB.
"""

from __future__ import annotations

import hashlib
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.core.chat_agent import (
    ExtractedClue,
    InvestigationChatState,
    _normalize_clue_value,
    build_investigation_plan,
    execute_chat_agent_loop,
    extract_clues_from_text,
)
from app.core.cross_correlation_engine import correlate_two_targets
from app.core.gemini_chat import (
    gemini_reason_and_extract,
    generate_gemini_chat_response,
)
from app.core.multi_platform_pivot import probe_multi_platform_profiles
from app.core.security import get_workspace_id, rate_limit_expensive
from app.db import get_db
from app.models import Case, Evidence, InvestigationBranch, Relationship, TargetInput
from app.reports.exporter import generate_html_dossier, generate_json_report, generate_markdown_report
from app.storage.repositories import audit_repository as audit_repo
from app.storage.repositories import conversation_repository as conv_repo
from app.storage.repositories import message_repository as msg_repo

router = APIRouter(prefix="/chat", tags=["Conversational Agent"])

# In-Memory Active Conversation Store (augments repository for live state)
_ACTIVE_CONVERSATIONS: dict[str, InvestigationChatState] = {}

# ── Pydantic request models ───────────────────────────────────────────────────


class StartConversationRequest(BaseModel):
    """POST /conversations — start an investigation from a natural-language message."""

    initial_message: str = Field(..., description="Natural-language clue description")
    title: str = "New Investigation"
    purpose: str = "Victim Assistance"


class ContinueMessageRequest(BaseModel):
    content: str = Field(..., description="Follow-up message or additional clues")


class PivotRequest(BaseModel):
    """POST /conversations/{conversation_id}/pivot — chain into a new finding."""

    pivot_target: str = Field(..., description="Target handle/entity discovered from parent finding")
    target_type: str = Field("username", description="Type of target (username, email, phone, etc.)")
    parent_target: str = Field("", description="Parent target from which this lead originated")
    parent_platform: str = Field("general", description="Platform where parent finding was located")
    reason: str = Field("", description="Optional context or reason for the pivot")
    search_depth: int = Field(1, description="Recursion depth for the pivot scan")


class ApprovePlanRequest(BaseModel):
    approved: bool = True
    search_depth: int = 1


class ExportRequest(BaseModel):
    format: str = Field("markdown", description="markdown | json | copy")


class OsintgramActionRequest(BaseModel):
    command: str = Field(..., description="info | propic | captions | hashtags | photos | exit")


class CorrelateRequest(BaseModel):
    target_a: str = Field(..., description="First target username/handle")
    target_b: str = Field(..., description="Second target username/handle")
    username: str | None = None


class MediaForensicsRequest(BaseModel):
    image_url: str = Field(..., description="Public image URL to analyze")
    target_handle: str | None = Field(None, description="Associated username or profile handle")
    platform: str | None = Field("general", description="Source platform (Instagram, GitHub, Reddit)")


class SetInstagramSessionRequest(BaseModel):
    session_id: str = Field(..., description="Instagram sessionid cookie value")
    conversation_id: str | None = Field(None, description="Optional active conversation ID to enrich")


class IgCollectorIngestRequest(BaseModel):
    collector_data: dict[str, Any] = Field(..., description="JSON payload captured by browser-side safe collector")
    conversation_id: str | None = Field(None, description="Optional active conversation ID to attach results to")


# ── Helpers ───────────────────────────────────────────────────────────────────


def _clue_to_dict(c: ExtractedClue) -> dict[str, Any]:
    """Serialise a clue for the client, masking sensitive values."""
    raw = c.raw_value
    masked = raw
    # Mask long alphanumeric values (wallets, hashes, etc.)
    if len(raw) > 20 and raw.replace("-", "").replace("+", "").isalnum():
        masked = raw[:6] + "…" + raw[-4:]
    return {
        "type": c.type,
        "value": raw,
        "masked": masked,
        "safe": c.safe_to_process,
    }


def _build_state_response(
    state: InvestigationChatState,
    *,
    clues: list[ExtractedClue] | None = None,
    rejected: list[str] | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Build the standard response envelope from agent state."""
    response: dict[str, Any] = {
        "conversation_id": state.conversation_id,
        "phase": state.status,
    }
    if message:
        response["message"] = message
    if clues is not None:
        response["clues"] = [_clue_to_dict(c) for c in clues if c.safe_to_process]
        response["rejected_clues"] = rejected or []
    if state.extracted_clues:
        response["extracted_clues"] = [_clue_to_dict(c) for c in state.extracted_clues if c.safe_to_process]
    if state.investigation_plan:
        response["plan"] = {
            "steps": [{"description": s.relevance_reason} for s in state.investigation_plan.steps]
        }
    if state.activity_log:
        response["activity"] = state.activity_log
    if getattr(state, "last_engagement", None):
        response["engagement"] = state.last_engagement
    if getattr(state, "last_chrono_timeline", None):
        response["chrono_timeline"] = state.last_chrono_timeline
    if getattr(state, "last_highlights", None):
        response["highlights"] = state.last_highlights
    if getattr(state, "last_media_forensics", None):
        response["media_forensics"] = state.last_media_forensics
    if getattr(state, "last_social_graph", None):
        response["social_graph"] = state.last_social_graph
    if getattr(state, "last_interest_profile", None):
        response["interest_profile"] = state.last_interest_profile
    if getattr(state, "last_platform_pivot", None):
        response["platform_pivot"] = state.last_platform_pivot
    if getattr(state, "last_financial_identifiers", None):
        response["financial_identifiers"] = state.last_financial_identifiers
    if getattr(state, "last_correlation", None):
        response["correlation"] = state.last_correlation
    if getattr(state, "last_recovery_telemetry", None):
        response["recovery_telemetry"] = state.last_recovery_telemetry
    if getattr(state, "last_handle_mutations", None):
        response["handle_mutations"] = state.last_handle_mutations
    if getattr(state, "last_facial_biometrics", None):
        response["facial_biometrics"] = state.last_facial_biometrics
    if getattr(state, "last_chrono_timeline", None):
        if state.last_chrono_timeline.get("narrative"):
            response["narrative"] = state.last_chrono_timeline["narrative"]
        if state.last_chrono_timeline.get("travel_routes"):
            response["travel_routes"] = state.last_chrono_timeline["travel_routes"]

    # Check for Instagram clues to attach Osintgram Command Hub (strictly for Instagram)
    INVALID_TARGETS = {
        "hey", "hi", "hello", "bhai", "bhaii", "target", "target_user", "target_profile",
        "find", "and", "the", "user", "username", "profile", "account", "handle", "instagram",
        "insta", "isntagram", "test", "null", "undefined",
    }
    ig_target = None
    all_clues = clues if clues is not None else state.extracted_clues
    is_ig_session = getattr(state, "primary_vector", "") == "instagram"

    for c in all_clues:
        if c.type == "url" and "instagram.com" in c.raw_value:
            parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
            if parts and parts[0].lower() not in INVALID_TARGETS:
                ig_target = parts[0]
                break
        elif getattr(c, "platform", None) == "instagram" and c.safe_to_process:
            val = (c.normalized_value or c.raw_value).lstrip("@").strip()
            if val.lower() not in INVALID_TARGETS:
                ig_target = val
                break
        elif is_ig_session and c.type in ("username", "display_name") and c.safe_to_process:
            val = (c.normalized_value or c.raw_value).lstrip("@").strip()
            if val.lower() not in INVALID_TARGETS:
                ig_target = val
                break

    if not ig_target:
        for c in all_clues:
            val = (c.normalized_value or c.raw_value).lstrip("@").strip()
            if val and val.lower() not in INVALID_TARGETS and len(val) >= 3 and not val.isdigit():
                ig_target = val
                break

    if ig_target and ig_target.lower() not in INVALID_TARGETS:
        response["osintgram_hub"] = {
            "username": ig_target,
            "options": [
                {"cmd": "info", "label": "ℹ️ info", "desc": "Basic profile data"},
                {"cmd": "propic", "label": "🖼️ propic", "desc": "Download & view profile picture"},
                {"cmd": "captions", "label": "📝 captions", "desc": "Post captions analysis"},
                {"cmd": "hashtags", "label": "🏷️ hashtags", "desc": "Used hashtags"},
                {"cmd": "photos", "label": "📸 photos", "desc": "Public media & gallery"},
                {"cmd": "exit", "label": "🚪 exit", "desc": "Close Osintgram prompt"},
            ],
        }

    # Dynamic Follow-Up Pivot Recommendations
    followups: list[dict[str, str]] = []
    seen_followups: set[str] = set()

    if ig_target:
        followups.append({
            "action": "instagram_deep",
            "label": f"📸 Mirror Instagram @{ig_target} bio & media",
            "target": ig_target,
            "type": "instagram",
            "parent": ig_target,
        })
        seen_followups.add(ig_target.lower())

    for c in all_clues:
        if not c.safe_to_process:
            continue
        val = (c.normalized_value or c.raw_value).lstrip("@").strip()
        low_val = val.lower()
        if low_val in seen_followups:
            continue

        if c.type in ("username", "display_name"):
            seen_followups.add(low_val)
            followups.append({
                "action": "pivot_deep_scan",
                "label": f"🔍 Pivot: Deep scan @{val}",
                "target": val,
                "type": "username",
                "parent": ig_target or val,
            })
        elif c.type == "email":
            seen_followups.add(low_val)
            followups.append({
                "action": "email_gateways",
                "label": f"📧 Probe gateways for {val}",
                "target": val,
                "type": "email",
                "parent": ig_target or val,
            })

        if len(followups) >= 3:
            break

    response["suggested_followups"] = followups

    if state.final_report:
        # final_report is a markdown string — wrap into report dict for the UI
        response["report"] = {
            "summary": f"Investigation complete. {len(state.evidence_ids)} evidence item(s) collected.",
            "evidence_summary": "\n".join(
                f"- {s['tool_name']}: {s['evidence_count']} item(s)" for s in state.completed_steps
            )
            or "No evidence collected.",
            "limitations": "All findings are based on publicly available information only. Findings are investigative leads requiring human review.",
            "next_steps": "Have a qualified investigator review all evidence before taking action.",
            "confidence_level": "medium" if state.evidence_ids else "low",
            "markdown": state.final_report,
        }
        response["phase"] = "done"
    return response


def _assert_conversation_access(
    conversation_id: str,
    request: Request | None,
    db: Session | None = None,
) -> dict[str, Any] | None:
    """Enforce per-workspace conversation isolation when workspace enforcement is active."""
    doc = conv_repo.get_by_id(conversation_id, db=db)
    if request is None or not getattr(settings, "ENFORCE_WORKSPACE_ISOLATION", True):
        return doc

    req_ws = get_workspace_id(request)
    is_prod = getattr(settings, "APP_ENV", "development").lower() == "production"

    if doc is None:
        if is_prod:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return None

    doc_ws = doc.get("workspace_id")
    if doc_ws is not None and doc_ws != req_ws:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if doc_ws is None and is_prod:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return doc


def _get_or_restore_conversation(
    conversation_id: str,
    db: Session,
    request: Request | None = None,
) -> InvestigationChatState:
    """Finds or seamlessly rehydrates an active conversation state from SQLite after access check."""
    doc = _assert_conversation_access(conversation_id, request, db)

    if conversation_id in _ACTIVE_CONVERSATIONS:
        return _ACTIVE_CONVERSATIONS[conversation_id]
    case: Case | None = None
    if doc and doc.get("case_id"):
        case = db.query(Case).filter(Case.id == doc["case_id"]).first()

    if not case:
        case = db.query(Case).order_by(Case.id.desc()).first()

    if not case:
        case = Case(
            title="Investigation Chat", purpose="Fraud Trace", authorization_acknowledged=True
        )
        db.add(case)
        db.commit()
        db.refresh(case)

    state = InvestigationChatState(
        conversation_id=conversation_id,
        case_id=case.id,
        user_objective=doc.get("initial_message", "") if doc else "",
        status=doc.get("phase", "idle") if doc else "idle",
    )

    # Rehydrate clues from SQLite TargetInputs
    if case and case.inputs:
        existing_norms = {c.normalized_value for c in state.extracted_clues}
        for inp in case.inputs:
            c_val = inp.normalized_value or inp.original_value
            if c_val not in existing_norms:
                existing_norms.add(c_val)
                state.extracted_clues.append(
                    ExtractedClue(
                        type=inp.type,
                        raw_value=inp.original_value,
                        normalized_value=inp.normalized_value,
                        safe_to_process=True,
                    )
                )

    # Rehydrate structured intelligence cards from persisted SQLite message metadata
    try:
        hist_msgs = msg_repo.list_by_conversation(conversation_id, db=db)
        for hm in reversed(hist_msgs):
            meta = hm.get("metadata") or {}
            if isinstance(meta, dict) and meta:
                for field_key, attr_name in (
                    ("social_graph", "last_social_graph"),
                    ("interest_profile", "last_interest_profile"),
                    ("engagement", "last_engagement"),
                    ("highlights", "last_highlights"),
                    ("chrono_timeline", "last_chrono_timeline"),
                ):
                    if meta.get(field_key) and not getattr(state, attr_name, None):
                        setattr(state, attr_name, meta[field_key])
                if any(getattr(state, a, None) for a in ("last_interest_profile", "last_engagement")):
                    break
    except Exception:
        pass

    _ACTIVE_CONVERSATIONS[conversation_id] = state
    return state


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.get("/conversations", response_model=list[dict[str, Any]])
def list_conversations(request: Request, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """List recent active conversations scoped to the caller's workspace."""
    enforce = getattr(settings, "ENFORCE_WORKSPACE_ISOLATION", True)
    ws_id = get_workspace_id(request) if enforce else None
    is_prod = getattr(settings, "APP_ENV", "development").lower() == "production"
    items = conv_repo.list_all(workspace_id=ws_id, include_unowned=(not is_prod))
    result: list[dict[str, Any]] = []
    for c in items:
        cid = c.get("conversation_id")
        title = c.get("title") or "New Investigation"
        init_msg = (c.get("initial_message") or "")[:140]
        clues_cnt = len(c.get("clues", []))
        result.append({
            "conversation_id": cid,
            "title": title,
            "initial_message": init_msg,
            "status": c.get("status", "active"),
            "phase": c.get("phase", "idle"),
            "created_at": c.get("created_at"),
            "updated_at": c.get("updated_at") or c.get("created_at"),
            "clues_count": clues_cnt,
        })
    return result


@router.delete("/conversations/{conversation_id}", response_model=dict[str, Any])
def delete_conversation(
    conversation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete an investigation conversation owned by the caller's workspace."""
    _assert_conversation_access(conversation_id, request, db)
    conv_repo.delete(conversation_id)
    if conversation_id in _ACTIVE_CONVERSATIONS:
        _ACTIVE_CONVERSATIONS.pop(conversation_id, None)
    return {"status": "success", "conversation_id": conversation_id, "deleted": True}


@router.post("/conversations", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def start_conversation(
    req: StartConversationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Start a new conversational investigation session.

    1. Creates a backing SQLite Case record for evidence/audit continuity.
    2. Persists a Conversation document via SQLite repository.
    3. Extracts clues from the initial_message immediately.
    4. Returns a plan-approval card if actionable clues found.
    """
    # Create SQLite Case (backward compat with evidence/audit system)
    case = Case(
        title=req.title,
        purpose=req.purpose,
        authorization_acknowledged=True,
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    # Create in-memory + repository conversation
    state = InvestigationChatState(case_id=case.id)
    _ACTIVE_CONVERSATIONS[state.conversation_id] = state

    # Persist to SQLite repository scoped to visitor workspace
    conv_repo.create(
        conversation_id=state.conversation_id,
        workspace_id=get_workspace_id(request),
        case_id=case.id,
        title=req.title,
        purpose=req.purpose,
        initial_message=req.initial_message,
        phase="extracting",
    )
    msg_repo.add_message(
        state.conversation_id, "user", req.initial_message, case_id=case.id, message_type="initial"
    )

    # Log audit
    audit_repo.log_event(
        "conversation_created",
        conversation_id=state.conversation_id,
        details=f"Case #{case.id}: '{req.title}'",
    )

    # 1. Gemini Brain Reasoning & Clue Extraction
    reasoning = await gemini_reason_and_extract(req.initial_message)
    is_investigation = reasoning.get("is_investigation", False)
    primary_vector = reasoning.get("primary_vector", "general")
    conversational_reply = reasoning.get("conversational_reply", "")
    state.primary_vector = primary_vector

    # 2. Extract structured clues using rule-based engine as well
    objective, clues = extract_clues_from_text(req.initial_message)
    state.user_objective = objective

    # Merge Gemini-extracted entities into clues if missing
    gemini_entities = reasoning.get("entities", [])
    seen_norms = {c.normalized_value for c in clues}
    for ent in gemini_entities:
        ent_type = ent.get("type", "note")
        ent_val = str(ent.get("value", "")).strip()
        ent_plat = ent.get("platform")
        if not ent_val:
            continue
        norm_val = _normalize_clue_value(ent_type, ent_val)
        if norm_val not in seen_norms:
            seen_norms.add(norm_val)
            clues.append(
                ExtractedClue(
                    type=ent_type,
                    raw_value=ent_val,
                    normalized_value=norm_val,
                    platform=ent_plat,
                    rationale=f"Identified by Gemini as {ent_type}",
                )
            )

    # If Gemini explicitly flagged platform as instagram on any clue
    if primary_vector == "instagram":
        for c in clues:
            if c.type == "username" and not c.platform:
                c.platform = "instagram"

    state.extracted_clues = clues
    safe_clues = [c for c in clues if c.safe_to_process]
    rejected = [c.raw_value for c in clues if not c.safe_to_process]

    # Save safe target inputs to SQLite
    for c in safe_clues:
        c_hash = hashlib.sha256(c.normalized_value.encode()).hexdigest()
        existing = (
            db.query(TargetInput)
            .filter(TargetInput.case_id == case.id, TargetInput.sha256 == c_hash)
            .first()
        )
        if not existing:
            db.add(
                TargetInput(
                    case_id=case.id,
                    type=c.type,
                    original_value=c.raw_value,
                    normalized_value=c.normalized_value,
                    sha256=c_hash,
                )
            )
    db.commit()

    # Smart conversation title derivation for chat history sidebar
    smart_title = req.title
    if safe_clues:
        primary_clue = safe_clues[0]
        smart_title = f"Target: {primary_clue.normalized_value}"
    elif req.initial_message.strip():
        clean_msg = req.initial_message.strip()
        smart_title = clean_msg[:32] + ("…" if len(clean_msg) > 32 else "")

    if smart_title and smart_title != "New Investigation":
        case.title = smart_title
        conv_repo.update(state.conversation_id, {"title": smart_title})
        db.commit()

    from app.core.instagram_session_manager import (
        extract_session_from_text,
        save_instagram_session_to_env,
        validate_instagram_session,
    )
    init_session = extract_session_from_text(req.initial_message)
    if init_session:
        save_instagram_session_to_env(init_session, workspace_id=get_workspace_id(request))
        await validate_instagram_session(init_session)
        reply_msg = (
            f"✅ **Instagram Session Connected Successfully!**\n\n"
            f"Session token ({init_session[:8]}...) `.env` mein persist ho gaya hai. "
            f"Ab aap koi bhi Instagram handle share karein (e.g. `check @target_user`) aur main unke saare following accounts aur interests extract kar dunga."
        )
        msg_repo.add_message(state.conversation_id, "ai", reply_msg)
        state.status = "done"
        res = _build_state_response(state, clues=[], rejected=rejected, message=reply_msg)
        res["phase"] = "done"
        return res

    # Check if user has specific targeted instructions or conversational intent
    targeted_intent_keywords = {
        "sirf", "only", "mat chalao", "bio", "caption", "captions", "kya", "kaise",
        "help", "kiska", "batao", "bata", "tell me", "check only", "just", "is se related",
        "nikal", "dekh", "following", "follower", "followers", "interest", "interests",
        "avatar", "propic", "image", "photo", "photos", "highlight", "highlights",
        "timeline", "tagged", "likes", "comments", "instagram", "insta", "scan", "check"
    }
    msg_lower = req.initial_message.lower()
    # Route directly to agentic dispatcher if any intent keywords match OR if prompt is a conversational sentence (>= 3 words)
    has_targeted_instruction = (
        any(kw in msg_lower for kw in targeted_intent_keywords)
        or len(req.initial_message.strip().split()) >= 3
    )

    if has_targeted_instruction:
        from app.core.agentic_dispatcher import execute_agentic_turn
        agentic_res = await execute_agentic_turn(
            conversation_id=state.conversation_id,
            user_message=req.initial_message,
            db=db,
        )
        state.status = "done"
        res = _build_state_response(state, message=agentic_res.get("message"))
        res["phase"] = "done"
        res["activity"] = agentic_res.get("activity", [])
        res["suggested_followups"] = agentic_res.get("suggested_followups", [])
        if agentic_res.get("media_forensics"):
            res["media_forensics"] = agentic_res["media_forensics"]
            state.last_media_forensics = agentic_res["media_forensics"]
        if agentic_res.get("social_graph"):
            res["social_graph"] = agentic_res["social_graph"]
            state.last_social_graph = agentic_res["social_graph"]
        if agentic_res.get("interest_profile"):
            res["interest_profile"] = agentic_res["interest_profile"]
            state.last_interest_profile = agentic_res["interest_profile"]
        if agentic_res.get("engagement"):
            res["engagement"] = agentic_res["engagement"]
            state.last_engagement = agentic_res["engagement"]
        if agentic_res.get("chrono_timeline"):
            res["chrono_timeline"] = agentic_res["chrono_timeline"]
            state.last_chrono_timeline = agentic_res["chrono_timeline"]
        if agentic_res.get("highlights"):
            res["highlights"] = agentic_res["highlights"]
            state.last_highlights = agentic_res["highlights"]
        if agentic_res.get("platform_pivot"):
            res["platform_pivot"] = agentic_res["platform_pivot"]
            state.last_platform_pivot = agentic_res["platform_pivot"]
        if agentic_res.get("financial_identifiers"):
            res["financial_identifiers"] = agentic_res["financial_identifiers"]
            state.last_financial_identifiers = agentic_res["financial_identifiers"]
        if agentic_res.get("recovery_telemetry"):
            res["recovery_telemetry"] = agentic_res["recovery_telemetry"]
            state.last_recovery_telemetry = agentic_res["recovery_telemetry"]
        if agentic_res.get("closest_friends"):
            res["closest_friends"] = agentic_res["closest_friends"]
        if agentic_res.get("chrono_rhythm"):
            res["chrono_rhythm"] = agentic_res["chrono_rhythm"]
        if agentic_res.get("handle_mutations"):
            res["handle_mutations"] = agentic_res["handle_mutations"]
            state.last_handle_mutations = agentic_res["handle_mutations"]
        if agentic_res.get("facial_biometrics"):
            res["facial_biometrics"] = agentic_res["facial_biometrics"]
            state.last_facial_biometrics = agentic_res["facial_biometrics"]
        return res

    # Case A: Casual conversation or greeting (no investigation requested)
    if (not is_investigation and not safe_clues) or (primary_vector == "general" and not safe_clues):
        state.status = "idle"
        reply_msg = conversational_reply or (
            "Haan bhai! Main **OsintGpt** hoon, aapka AI-powered OSINT investigator. "
            "Koi bhi phone number, UPI ID, username, Instagram handle, domain ya email share karo shuru karne ke liye."
        )
        msg_repo.add_message(state.conversation_id, "ai", reply_msg)
        return _build_state_response(state, clues=[], rejected=rejected, message=reply_msg)

    # Case B: Investigation requested
    if safe_clues:
        plan = build_investigation_plan(objective, safe_clues, max_budget=state.query_budget)
        state.investigation_plan = plan
        state.status = "approval"
        conv_repo.update(state.conversation_id, {"phase": "approval"})

        # Only activate Osintgram prompt if this is specifically an Instagram investigation
        ig_target = None
        if primary_vector == "instagram" or any(getattr(c, "platform", None) == "instagram" for c in safe_clues):
            for c in safe_clues:
                if (c.type == "username" or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                    ig_target = c.normalized_value or c.raw_value
                    break
                elif c.type == "url" and "instagram.com" in c.raw_value:
                    parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                    if parts:
                        ig_target = parts[0]
                        break

        if ig_target:
            from app.tools.adapters.osintgram_adapter import OsintgramAdapter

            adapter = OsintgramAdapter()
            web_info = await adapter._fetch_public_web_info(ig_target)
            ig_exists = web_info and web_info.get("status_code") == 200

            status_line = (
                f"✅ **Instagram par account exist karta hai:** [instagram.com/{ig_target}](https://www.instagram.com/{ig_target}/)"
                if ig_exists
                else f"🔍 Target identifier: `@{ig_target}`"
            )

            ai_greeting = (
                f"{conversational_reply}\n\n"
                f"### 📸 Instagram Profile: `@{ig_target}`\n\n"
                f"{status_line}\n\n"
                f"**Osintgram prompt active hai — commands enter karo:**\n\n"
                f"• `info` 👉 Basic profile data\n"
                f"• `propic` 👉 Profile picture download karne ke liye\n"
                f"• `captions` 👉 Posts ke captions list karne ke liye\n"
                f"• `hashtags` 👉 Used hashtags nikalne ke liye\n"
                f"• `photos` 👉 Public photos download karne ke liye\n"
                f"• `exit` 👉 Bahar aane ke liye\n\n"
                f"👇 *Neeche buttons par click karo ya chat me command type karo:*"
            )
        else:
            clues_summary = ", ".join([f"`{c.raw_value}` ({c.type})" for c in safe_clues])
            ai_greeting = (
                f"{conversational_reply}\n\n"
                f"Target clue(s) identify ho gaye hain: {clues_summary}.\n\n"
                "Neeche diye gaye automated OSINT plan ko **Approve** karo to start reconnaissance."
            )

        msg_repo.add_message(state.conversation_id, "ai", ai_greeting)
        return _build_state_response(
            state,
            clues=safe_clues,
            rejected=rejected,
            message=ai_greeting,
        )

    # Fallback if no safe clues found
    state.status = "idle"
    resp_msg = conversational_reply or "Main **OsintGpt** hoon, ready to investigate. Koi bhi clue share karein."
    msg_repo.add_message(state.conversation_id, "ai", resp_msg)
    return _build_state_response(state, clues=[], rejected=rejected, message=resp_msg)


@router.post("/conversations/{conversation_id}/messages", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def send_user_message(
    conversation_id: str,
    req: ContinueMessageRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Continue an existing conversation with follow-up clues or instructions.
    Re-runs extraction and rebuilds the investigation plan.
    Supports direct Osintgram commands (info, propic, captions, hashtags, photos, exit).
    """
    state = _get_or_restore_conversation(conversation_id, db, request)

    msg_repo.add_message(conversation_id, "user", req.content)

    from app.core.instagram_session_manager import (
        extract_session_from_text,
        validate_instagram_session,
        save_instagram_session_to_env,
        extract_pasted_following_handles,
    )

    # A. Check for in-chat Instagram session configuration
    extracted_session = extract_session_from_text(req.content)
    if extracted_session:
        save_instagram_session_to_env(extracted_session, workspace_id=get_workspace_id(request))
        await validate_instagram_session(extracted_session)

        # Look up active target username from clues or state
        target_username = None
        for c in state.extracted_clues:
            if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                target_username = c.normalized_value or c.raw_value
                break
            elif c.type == "url" and "instagram.com" in c.raw_value:
                parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                if parts:
                    target_username = parts[0]
                    break

        if target_username:
            from app.tools.adapters.osintgram_adapter import OsintgramAdapter
            from app.core.interest_profiler import build_interest_profile

            adapter = OsintgramAdapter()
            graph_res = await adapter.execute_action(target_username, "followings")
            accounts = graph_res.get("accounts", [])
            profile = await build_interest_profile(
                username=target_username,
                following_list=accounts,
                following_count=len(accounts) or graph_res.get("count"),
            )
            ai_msg = (
                f"✅ **Instagram Session Connected & Authenticated!**\n\n"
                f"Maine `sessionid` successfully save kar liya hai. "
                f"`@{target_username}` ke **{len(accounts)}** following accounts extract ho gaye hain aur unka interest graph classify kar diya hai.\n\n"
                f"{profile['markdown']}"
            )
            msg_repo.add_message(conversation_id, "ai", ai_msg)
            res = _build_state_response(state, message=ai_msg)
            res["social_graph"] = graph_res
            res["interest_profile"] = {
                "tool": "infer_instagram_interests",
                "status": "success",
                "username": target_username,
                "profile": profile,
                "interests": profile.get("interests", []),
                "top_interests": profile.get("interests", []),
                "ai_summary": profile.get("ai_summary"),
                "markdown": profile.get("markdown", ""),
            }
            res["phase"] = "done"
            return res
        else:
            ai_msg = (
                f"✅ **Instagram Session Connected Successfully!**\n\n"
                f"Session token ({extracted_session[:8]}...) `.env` mein persist ho gaya hai. "
                f"Ab aap koi bhi Instagram handle share karein (e.g. `check @target_user`) aur main unke saare following accounts aur interests extract kar dunga."
            )
            msg_repo.add_message(conversation_id, "ai", ai_msg)
            res = _build_state_response(state, message=ai_msg)
            res["phase"] = "done"
            return res

    # B. Check for interactive pasted following handles
    pasted_handles = extract_pasted_following_handles(req.content)
    if pasted_handles and len(pasted_handles) >= 2:
        from app.core.celebrity_detector import classify_following_list
        from app.core.interest_profiler import build_interest_profile

        target_username = "target_profile"
        for c in state.extracted_clues:
            if c.type in ("username", "display_name") and c.safe_to_process:
                target_username = c.normalized_value or c.raw_value
                break

        following_dicts = [{"username": h, "follower_count": None, "is_verified": False} for h in pasted_handles]
        classification = classify_following_list(following_dicts)
        profile = await build_interest_profile(
            username=target_username,
            following_list=following_dicts,
            following_count=len(pasted_handles),
        )
        ai_msg = (
            f"🎯 **Following-Derived Interest Intelligence for `@{target_username}`**\n\n"
            f"Aapke provide kiye gaye **{len(pasted_handles)}** accounts analyse karke maine following network classify kar diya hai:\n\n"
            f"{classification['summary_md']}\n\n"
            f"{profile['markdown']}"
        )
        msg_repo.add_message(conversation_id, "ai", ai_msg)
        res = _build_state_response(state, message=ai_msg)
        res["social_graph"] = {
            "tool": "get_instagram_social_graph",
            "status": "success",
            "username": target_username,
            "action": "followings",
            "count": len(pasted_handles),
            "accounts": following_dicts,
            "celebrity_classification": classification,
            "markdown": classification["summary_md"],
        }
        res["interest_profile"] = {
            "tool": "infer_instagram_interests",
            "status": "success",
            "username": target_username,
            "profile": profile,
            "interests": profile.get("interests", []),
            "top_interests": profile.get("interests", []),
            "ai_summary": profile.get("ai_summary"),
            "markdown": profile.get("markdown", ""),
        }
        res["phase"] = "done"
        return res

    clean_text = req.content.strip().lower()

    # 1a. Explicit Map / Chrono Location intent interception
    is_map_intent = any(kw in clean_text for kw in ("map", "location", "movement", "geotag", "kahan gaya", "kaha gaya", "flight"))
    if is_map_intent:
        target_username = None
        for c in state.extracted_clues:
            if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                target_username = c.normalized_value or c.raw_value
                break
            elif c.type == "url" and "instagram.com" in c.raw_value:
                parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                if parts:
                    target_username = parts[0]
                    break
        if not target_username:
            import re
            m = re.search(r"@([a-zA-Z0-9_\.]{3,30})", req.content)
            if m:
                target_username = m.group(1)
        if not target_username:
            target_username = "target_user"

        from app.core.instagram_chrono_locator import fetch_public_chrono_timeline
        chrono_res = await fetch_public_chrono_timeline(target_username, limit=12)
        state.last_chrono_timeline = chrono_res

        map_count = len(chrono_res.get("map_markers", []))
        routes_count = len(chrono_res.get("travel_routes", []))
        ai_msg = (
            f"🗺️ **Live Movement Map & Geotag Ledger Generated for `@{target_username}`!**\n\n"
            f"Maine **{map_count} location markers** aur **{routes_count} travel/flight vectors** resolve kar diye hain.\n"
            f"Right side panel mein **[🗺️ MAP]** tab par interactive map open ho gaya hai. Aap zoom/pan karke pins aur flight paths inspect kar sakte hain!\n\n"
            f"{chrono_res.get('markdown', '')}"
        )
        msg_repo.add_message(conversation_id, "ai", ai_msg)
        res = _build_state_response(state, message=ai_msg)
        res["chrono_timeline"] = chrono_res
        res["open_tab"] = "map"
        res["phase"] = "done"
        return res

    # 1b. Explicit Password Reset & Recovery Intent Interception
    is_recovery_intent = any(
        kw in clean_text
        for kw in (
            "reset password",
            "password reset",
            "forget password",
            "forgot password",
            "recovery",
            "masked",
            "unmask",
            "reswet",
            "phone number nikaal",
            "email nikaal",
            "phone nikaal",
            "rmail",
            "toutatis",
            "password endpoint",
            "guessed email",
            "masked number",
            "guessed number",
            "masked email",
            "reset endpoint",
            "contact telemetry",
            "mask:",
            "permutation",
            "permutations",
            "holehe",
            "instagram recovery",
            "password recovery",
            "real guessed",
            "real masked",
        )
    )
    if is_recovery_intent:
        import re
        target_username = None

        # 1. First priority: Handle explicitly mentioned in the user message
        m_msg = re.search(r"@([a-zA-Z0-9_\.]{3,30})", req.content)
        if m_msg:
            target_username = m_msg.group(1)

        # 2. Second priority: Handle in this conversation's own title or initial message
        if not target_username:
            conv_doc = conv_repo.get_by_id(conversation_id)
            if conv_doc:
                m_t = re.search(r"@([a-zA-Z0-9_\.]{3,30})", conv_doc.get("title", "") + " " + conv_doc.get("initial_message", ""))
                if m_t:
                    target_username = m_t.group(1)

        # 3. Third priority: Objective or clues associated with state
        if not target_username and getattr(state, "user_objective", None):
            m_obj = re.search(r"@([a-zA-Z0-9_\.]{3,30})", state.user_objective)
            if m_obj:
                target_username = m_obj.group(1)

        if not target_username:
            for c in state.extracted_clues:
                if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                    target_username = c.normalized_value or c.raw_value
                    break
                elif c.type == "url" and "instagram.com" in c.raw_value:
                    parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                    if parts:
                        target_username = parts[0]
                        break

        # 4. Fourth priority: Previous recovery telemetry target username
        if (not target_username or target_username == "target_user") and getattr(state, "last_recovery_telemetry", None):
            prev_u = state.last_recovery_telemetry.get("username")
            if prev_u and prev_u != "target_user":
                target_username = prev_u

        if not target_username:
            target_username = "target_user"

        # Check if user provided an explicit mask string in the message
        m_mask = re.search(r"([a-zA-Z0-9_\.\*]*\*{1,}[a-zA-Z0-9_\.\*]*@[a-zA-Z0-9_\.\*]+\.[a-zA-Z]+)", req.content)
        provided_mask = m_mask.group(1) if m_mask else None

        # Fallback to previously extracted or provided mask in state
        if not provided_mask and getattr(state, "last_recovery_telemetry", None):
            prev_mask = state.last_recovery_telemetry.get("masked_email")
            if prev_mask and "*" in prev_mask:
                provided_mask = prev_mask

        known_hints = [c.raw_value for c in state.extracted_clues if c.safe_to_process]

        from app.core.instagram_recovery_hunter import probe_instagram_recovery
        rec_res = await probe_instagram_recovery(
            username=target_username,
            provided_mask=provided_mask,
            known_hints=known_hints,
        )
        state.last_recovery_telemetry = rec_res

        ai_msg = rec_res.get("markdown", "")
        msg_repo.add_message(conversation_id, "ai", ai_msg)
        res = _build_state_response(state, message=ai_msg)
        res["recovery_telemetry"] = rec_res
        res["open_tab"] = "footprint"
        res["phase"] = "done"
        return res

    # 1c. Explicit Handle Mutation Intent Interception
    is_mutation_intent = any(
        kw in clean_text
        for kw in (
            "mutate",
            "mutation",
            "username variants",
            "evolve username",
            "alternate handles",
            "alternate accounts",
            "mutated",
            "handle variants",
            "hunt mutations",
        )
    )
    if is_mutation_intent:
        import re
        target_username = None
        m_msg = re.search(r"@([a-zA-Z0-9_\.]{3,30})", req.content)
        if m_msg:
            target_username = m_msg.group(1)

        if not target_username:
            conv_doc = conv_repo.get_by_id(conversation_id)
            if conv_doc:
                m_t = re.search(r"@([a-zA-Z0-9_\.]{3,30})", conv_doc.get("title", "") + " " + conv_doc.get("initial_message", ""))
                if m_t:
                    target_username = m_t.group(1)

        if not target_username:
            for c in state.extracted_clues:
                if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                    target_username = c.normalized_value or c.raw_value
                    break

        if not target_username:
            target_username = "target_user"

        # Try to infer target full name
        target_name = None

        known_hints = [c.raw_value for c in state.extracted_clues if c.safe_to_process]

        from app.core.handle_mutation_engine import sweep_handle_mutations
        mut_res = await sweep_handle_mutations(
            base_handle=target_username,
            full_name=target_name,
            known_hints=known_hints,
        )
        state.last_handle_mutations = mut_res

        ai_msg = mut_res.get("markdown", "")
        msg_repo.add_message(conversation_id, "ai", ai_msg)
        res = _build_state_response(state, message=ai_msg)
        res["handle_mutations"] = mut_res
        res["open_tab"] = "pivot"
        res["phase"] = "done"
        return res

    # 1d. Explicit Facial Biometric Intent Interception
    is_biometric_intent = any(
        kw in clean_text
        for kw in (
            "match face",
            "facial match",
            "compare face",
            "compare photos",
            "face recognition",
            "chehra match",
            "biometric",
            "facial biometric",
        )
    )
    if is_biometric_intent:
        import re
        target_username = None
        m_msg = re.search(r"@([a-zA-Z0-9_\.]{3,30})", req.content)
        if m_msg:
            target_username = m_msg.group(1)
        if not target_username:
            target_username = "target_user"

        # Extract URLs if present in prompt
        found_urls = re.findall(r"https?://[^\s<>\"']+", req.content)
        ref_img = found_urls[0] if found_urls else "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80"
        cand_img = found_urls[1] if len(found_urls) > 1 else ref_img

        from app.core.facial_biometric_matcher import compare_facial_biometrics
        bio_res = await compare_facial_biometrics(
            reference_image=ref_img,
            candidate_image=cand_img,
            candidate_label=f"Discovered Avatar for @{target_username}",
            target_username=target_username,
        )
        state.last_facial_biometrics = bio_res

        ai_msg = bio_res.get("markdown", "")
        msg_repo.add_message(conversation_id, "ai", ai_msg)
        res = _build_state_response(state, message=ai_msg)
        res["facial_biometrics"] = bio_res
        res["phase"] = "done"
        return res

    # 1. Check for Osintgram command interception (only for Instagram sessions)
    osintgram_cmds = {"info", "propic", "captions", "hashtags", "photos", "exit"}
    matched_cmd = None
    if clean_text in osintgram_cmds:
        matched_cmd = clean_text
    elif clean_text.startswith("osintgram "):
        sub = clean_text.split("osintgram ", 1)[-1].strip()
        if sub in osintgram_cmds:
            matched_cmd = sub

    is_ig_session = getattr(state, "primary_vector", "") == "instagram" or any(
        getattr(c, "platform", None) == "instagram" for c in state.extracted_clues
    )

    if matched_cmd and is_ig_session:
        # Resolve target username from clues or state
        target_username = None
        for c in state.extracted_clues:
            if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                target_username = c.normalized_value or c.raw_value
                break
            elif c.type == "url" and "instagram.com" in c.raw_value:
                parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                if parts:
                    target_username = parts[0]
                    break

        if target_username:
            from app.tools.adapters.osintgram_adapter import OsintgramAdapter

            adapter = OsintgramAdapter()
            action_res = await adapter.execute_action(target_username, matched_cmd)
            ai_msg = action_res["markdown"]
            msg_repo.add_message(conversation_id, "ai", ai_msg)
            res = _build_state_response(state, message=ai_msg)
            res["osintgram_result"] = action_res
            return res

    # 2. Autonomous Conversational Agentic Turn (Gemini Function Calling + ReAct + SQLite Memory)
    from app.core.agentic_dispatcher import execute_agentic_turn

    agentic_res = await execute_agentic_turn(
        conversation_id=conversation_id,
        user_message=req.content,
        db=db,
    )

    # Sync any discovered clues into in-memory state
    new_clues = agentic_res.get("clues", [])
    if new_clues:
        existing_norms = {c.normalized_value for c in state.extracted_clues}
        for nc in new_clues:
            val = str(nc.get("value", "")).strip()
            if val and val.lower() not in existing_norms:
                existing_norms.add(val.lower())
                state.extracted_clues.append(
                    ExtractedClue(
                        type=nc.get("type", "note"),
                        raw_value=val,
                        normalized_value=val.lower(),
                        rationale=nc.get("rationale", "Discovered by Agentic Tool"),
                    )
                )

    state.status = "done"

    res = _build_state_response(state, message=agentic_res.get("message"))
    res["phase"] = "done"
    res["activity"] = agentic_res.get("activity", [])
    res["suggested_followups"] = agentic_res.get("suggested_followups", [])
    if agentic_res.get("media_forensics"):
        res["media_forensics"] = agentic_res["media_forensics"]
        state.last_media_forensics = agentic_res["media_forensics"]
    if agentic_res.get("social_graph"):
        res["social_graph"] = agentic_res["social_graph"]
        state.last_social_graph = agentic_res["social_graph"]
    if agentic_res.get("interest_profile"):
        res["interest_profile"] = agentic_res["interest_profile"]
        state.last_interest_profile = agentic_res["interest_profile"]
    if agentic_res.get("engagement"):
        res["engagement"] = agentic_res["engagement"]
        state.last_engagement = agentic_res["engagement"]
    if agentic_res.get("chrono_timeline"):
        res["chrono_timeline"] = agentic_res["chrono_timeline"]
        state.last_chrono_timeline = agentic_res["chrono_timeline"]
    if agentic_res.get("highlights"):
        res["highlights"] = agentic_res["highlights"]
        state.last_highlights = agentic_res["highlights"]
    if agentic_res.get("platform_pivot"):
        res["platform_pivot"] = agentic_res["platform_pivot"]
        state.last_platform_pivot = agentic_res["platform_pivot"]
    if agentic_res.get("financial_identifiers"):
        res["financial_identifiers"] = agentic_res["financial_identifiers"]
        state.last_financial_identifiers = agentic_res["financial_identifiers"]
    if agentic_res.get("handle_mutations"):
        res["handle_mutations"] = agentic_res["handle_mutations"]
        state.last_handle_mutations = agentic_res["handle_mutations"]
    if agentic_res.get("facial_biometrics"):
        res["facial_biometrics"] = agentic_res["facial_biometrics"]
        state.last_facial_biometrics = agentic_res["facial_biometrics"]
    if agentic_res.get("recovery_telemetry"):
        res["recovery_telemetry"] = agentic_res["recovery_telemetry"]
        state.last_recovery_telemetry = agentic_res["recovery_telemetry"]
    if agentic_res.get("closest_friends"):
        res["closest_friends"] = agentic_res["closest_friends"]
    if agentic_res.get("chrono_rhythm"):
        res["chrono_rhythm"] = agentic_res["chrono_rhythm"]
    return res


@router.post("/conversations/{conversation_id}/pivot", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def pivot_investigation(
    conversation_id: str,
    req: PivotRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Chained Pivot Execution:
    Links parent finding to newly discovered lead, records branch in SQLite,
    and builds an investigation plan targeted specifically to the pivoted entity.
    """
    state = _get_or_restore_conversation(conversation_id, db, request)

    clean_target = req.pivot_target.lstrip("@").strip()
    clean_parent = req.parent_target.lstrip("@").strip() if req.parent_target else "initial_target"

    # Determine hop number based on existing branches
    existing_branches = (
        db.query(InvestigationBranch)
        .filter(InvestigationBranch.case_id == state.case_id)
        .all()
    )
    hop_number = len(existing_branches) + 2

    # 1. Record InvestigationBranch in SQLite
    import uuid as _uuid
    branch_id = f"branch_{_uuid.uuid4().hex[:8]}"
    new_branch = InvestigationBranch(
        branch_id=branch_id,
        parent_branch_id=clean_parent or None,
        case_id=state.case_id,
        trigger_evidence_ids=json.dumps([]),
        entity_value=clean_target,
        entity_type=req.target_type,
        action="pivot_deep_scan",
        objective=f"Hop #{hop_number} Pivot: Investigate '{clean_target}' chained from '{clean_parent}' ({req.parent_platform})",
        reason=req.reason or f"Discovered via {req.parent_platform} finding on parent target {clean_parent}",
        status="queued",
        depth=hop_number,
        priority=0.85,
    )
    db.add(new_branch)

    # 2. Add TargetInput to SQLite
    c_hash = hashlib.sha256(clean_target.lower().encode()).hexdigest()
    existing_inp = (
        db.query(TargetInput)
        .filter(TargetInput.case_id == state.case_id, TargetInput.sha256 == c_hash)
        .first()
    )
    if not existing_inp:
        db.add(
            TargetInput(
                case_id=state.case_id,
                type=req.target_type,
                original_value=req.pivot_target,
                normalized_value=clean_target,
                sha256=c_hash,
            )
        )
    db.commit()

    # 3. Create Pivot Clue & Targeted Investigation Plan
    pivot_clue = ExtractedClue(
        type=req.target_type,
        raw_value=req.pivot_target,
        normalized_value=clean_target,
        platform=req.parent_platform if req.parent_platform != "general" else None,
        rationale=f"Hop #{hop_number} pivot lead discovered from {clean_parent} ({req.parent_platform})",
        safe_to_process=True,
    )

    # Append to state clues if not already present
    if not any(c.normalized_value == clean_target for c in state.extracted_clues):
        state.extracted_clues.append(pivot_clue)

    # Build plan ONLY for the new pivot target!
    plan = build_investigation_plan(
        f"Hop #{hop_number} Reconnaissance on {clean_target}",
        [pivot_clue],
        max_budget=state.query_budget,
    )
    state.investigation_plan = plan
    state.status = "approval"

    # 4. Save messages in chat_messages table
    user_msg_content = f"Investigate handle @{clean_target} with Deep Search (Hop #{hop_number} pivot from @{clean_parent})"
    msg_repo.add_message(
        conversation_id,
        "user",
        user_msg_content,
        message_type="pivot",
        metadata={
            "is_pivot": True,
            "parent_target": clean_parent,
            "pivot_target": clean_target,
            "parent_platform": req.parent_platform,
            "hop_number": hop_number,
        },
        case_id=state.case_id,
    )

    ai_msg_content = (
        f"🔗 **Hop #{hop_number} Pivot Engaged**: Discovered lead `{clean_target}` "
        f"from `{clean_parent}` ({req.parent_platform.capitalize()}).\n\n"
        f"Reconnaissance plan targeted exclusively to `{clean_target}` is ready."
    )
    msg_repo.add_message(
        conversation_id,
        "ai",
        ai_msg_content,
        message_type="plan",
        metadata={
            "is_pivot": True,
            "parent_target": clean_parent,
            "pivot_target": clean_target,
            "parent_platform": req.parent_platform,
            "hop_number": hop_number,
        },
        case_id=state.case_id,
    )

    # 5. Return response envelope
    res = _build_state_response(state, clues=[pivot_clue], message=ai_msg_content)
    res["is_pivot"] = True
    res["pivot_info"] = {
        "parent_target": clean_parent,
        "pivot_target": clean_target,
        "parent_platform": req.parent_platform,
        "hop_number": hop_number,
    }
    return res


@router.post("/conversations/{conversation_id}/osintgram", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def execute_osintgram_endpoint(
    conversation_id: str,
    req: OsintgramActionRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Dedicated endpoint to execute 1-click interactive Osintgram actions.
    """
    state = _get_or_restore_conversation(conversation_id, db, request)

    username = req.username
    if not username:
        for c in state.extracted_clues:
            if c.type in ("username", "display_name") and c.safe_to_process:
                username = c.normalized_value or c.raw_value
                break
            elif c.type == "url" and "instagram.com" in c.raw_value:
                parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                if parts:
                    username = parts[0]
                    break

    if not username:
        username = "target"

    from app.tools.adapters.osintgram_adapter import OsintgramAdapter

    adapter = OsintgramAdapter()
    action_res = await adapter.execute_action(username, req.command)

    msg_repo.add_message(conversation_id, "user", f"[Osintgram Action] {req.command} @{username}")
    msg_repo.add_message(conversation_id, "ai", action_res["markdown"])

    res = _build_state_response(state, message=action_res["markdown"])
    res["osintgram_result"] = action_res
    return res


@router.post("/conversations/{conversation_id}/media-forensics", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def execute_media_forensics_endpoint(
    conversation_id: str,
    req: MediaForensicsRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Executes deep visual media forensics:
    - EXIF & GPS coordinate extraction
    - 1-click Reverse Image Search URLs (Google Lens, Yandex, Bing Visual)
    - Grounded Multimodal Vision AI scene & verbatim OCR analysis
    """
    from app.core.vision_forensics import inspect_media_target

    state = _get_or_restore_conversation(conversation_id, db, request)

    forensics_res = await inspect_media_target(
        image_url=req.image_url,
        target_handle=req.target_handle,
        platform=req.platform,
    )

    ocr_items = forensics_res.get("vision", {}).get("ocr_text", [])
    landmarks = forensics_res.get("vision", {}).get("landmarks", [])
    exif = forensics_res.get("exif", {})

    lines = [
        f"📸 **Image & Visual Forensics Report** for `@{req.target_handle or 'asset'}` ({req.platform.capitalize()}):",
        f"- **Asset Category**: {forensics_res.get('vision', {}).get('asset_category', 'photo')}",
    ]

    if exif.get("has_exif"):
        lines.append(f"- **Camera Hardware**: {exif.get('camera_make', '')} {exif.get('camera_model', '')}".strip())
        if exif.get("datetime_original"):
            lines.append(f"- **Capture Timestamp**: {exif.get('datetime_original')}")
        if exif.get("gps"):
            lines.append(f"- 📍 **Embedded GPS Pin**: [View on Google Maps]({exif['gps']['maps_url']})")
    else:
        lines.append(f"- **EXIF Status**: {exif.get('note', 'Stripped by CDN')}")

    if ocr_items:
        lines.append(f"- 📝 **Transcribed OCR Text**: {', '.join(ocr_items[:8])}")

    if landmarks:
        lines.append(f"- 🏛️ **Landmarks / Architecture**: {', '.join(landmarks[:5])}")

    msg_text = "\n".join(lines)
    msg_repo.add_message(
        conversation_id,
        "ai",
        msg_text,
        message_type="media_forensics",
        metadata={"image_forensics": forensics_res},
        case_id=state.case_id,
    )

    return {
        "conversation_id": conversation_id,
        "media_forensics": forensics_res,
        "message": msg_text,
    }


@router.post("/set-instagram-session", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def set_instagram_session_endpoint(
    req: SetInstagramSessionRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Saves an Instagram sessionid cookie scoped cleanly to the caller workspace
    (persisted to .env only in development). If an active conversation with an
    Instagram target is provided, triggers following crawling and interest mapping.
    """
    from app.core.instagram_session_manager import (
        save_instagram_session_to_env,
        validate_instagram_session,
    )

    clean_id = req.session_id.strip()
    if not clean_id:
        raise HTTPException(status_code=400, detail="session_id cannot be empty")

    ws_id = get_workspace_id(request)
    save_instagram_session_to_env(clean_id, workspace_id=ws_id)
    val = await validate_instagram_session(clean_id)

    is_prod = getattr(settings, "APP_ENV", "development").lower() == "production"
    res_payload: dict[str, Any] = {
        "status": "success",
        "validation": val,
        "message": (
            "✅ Instagram session connected privately for this browser workspace."
            if is_prod
            else "✅ Instagram session saved successfully into .env and runtime settings."
        ),
    }

    if req.conversation_id:
        state = _get_or_restore_conversation(req.conversation_id, db, request)
        target_username = None
        for c in state.extracted_clues:
            if (c.type in ("username", "display_name") or getattr(c, "platform", None) == "instagram") and c.safe_to_process:
                target_username = c.normalized_value or c.raw_value
                break
            elif c.type == "url" and "instagram.com" in c.raw_value:
                parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
                if parts:
                    target_username = parts[0]
                    break

        if target_username:
            from app.tools.adapters.osintgram_adapter import OsintgramAdapter
            from app.core.interest_profiler import build_interest_profile

            adapter = OsintgramAdapter()
            graph_res = await adapter.execute_action(target_username, "followings")
            accounts = graph_res.get("accounts", [])
            profile = await build_interest_profile(
                username=target_username,
                following_list=accounts,
                following_count=len(accounts) or graph_res.get("count"),
            )
            ai_msg = (
                f"✅ **Instagram Session Authenticated!**\n\n"
                f"`@{target_username}` ke **{len(accounts)}** following accounts successfully crawl ho gaye hain "
                f"aur unka deep interest breakdown taiyaar hai:\n\n"
                f"{profile['markdown']}"
            )
            msg_repo.add_message(req.conversation_id, "ai", ai_msg)
            res_payload["message"] = ai_msg
            res_payload["social_graph"] = graph_res
            res_payload["interest_profile"] = {
                "tool": "infer_instagram_interests",
                "status": "success",
                "username": target_username,
                "profile": profile,
                "interests": profile.get("interests", []),
                "top_interests": profile.get("interests", []),
                "ai_summary": profile.get("ai_summary"),
                "markdown": profile.get("markdown", ""),
            }

    return res_payload


def _persist_ig_collector_result(
    enriched: dict[str, Any],
    conversation_id: str | None,
    db: Session,
    request: Request,
    *,
    source_label: str = "Safe Browser",
) -> dict[str, Any]:
    """Persist enriched Instagram collector results into conversation state and SQLite."""
    target_username = enriched["username"]
    ws_id = get_workspace_id(request)

    if conversation_id:
        state = _get_or_restore_conversation(conversation_id, db, request)
        conv_id = conversation_id
    else:
        case = Case(
            title=f"IG {source_label}: @{target_username}",
            purpose="Browser-Native OSINT",
            authorization_acknowledged=True,
        )
        db.add(case)
        db.commit()
        db.refresh(case)
        conv_doc = conv_repo.create(
            title=f"Target: @{target_username}",
            purpose="Browser-Native OSINT",
            initial_message=f"{source_label} Instagram recon for @{target_username}",
            case_id=case.id,
            workspace_id=ws_id,
            db=db,
        )
        conv_id = conv_doc["conversation_id"]
        state = InvestigationChatState(
            conversation_id=conv_id,
            case_id=case.id,
            user_objective=f"{source_label} Instagram recon for @{target_username}",
            status="done",
            primary_vector="instagram",
        )
        _ACTIVE_CONVERSATIONS[conv_id] = state
        msg_repo.add_message(
            conv_id,
            "user",
            f"{source_label} Instagram recon for @{target_username}",
            case_id=case.id,
            message_type="initial",
            db=db,
        )

    state.primary_vector = "instagram"
    existing_norms = {c.normalized_value for c in state.extracted_clues}
    if target_username and target_username.lower() not in existing_norms:
        state.extracted_clues.insert(
            0,
            ExtractedClue(
                type="username",
                raw_value=target_username,
                normalized_value=target_username.lower(),
                platform="instagram",
                safe_to_process=True,
                rationale=f"Collected via {source_label}",
            ),
        )
        if state.case_id:
            import hashlib
            c_hash = hashlib.sha256(target_username.lower().encode()).hexdigest()
            if not db.query(TargetInput).filter(TargetInput.case_id == state.case_id, TargetInput.sha256 == c_hash).first():
                db.add(TargetInput(
                    case_id=state.case_id,
                    type="username",
                    original_value=target_username,
                    normalized_value=target_username.lower(),
                    sha256=c_hash,
                ))
                try:
                    db.commit()
                except Exception:
                    db.rollback()

    state.status = "done"
    state.activity_log = enriched.get("activity", [])
    if enriched.get("social_graph"):
        state.last_social_graph = enriched["social_graph"]
    if enriched.get("interest_profile"):
        state.last_interest_profile = enriched["interest_profile"]
    if enriched.get("engagement"):
        state.last_engagement = enriched["engagement"]
    if enriched.get("highlights"):
        state.last_highlights = enriched["highlights"]
    if enriched.get("chrono_timeline"):
        state.last_chrono_timeline = enriched["chrono_timeline"]

    ai_msg = enriched["message"]
    msg_meta = {
        "source": "safe_browser_collector",
        "social_graph": enriched.get("social_graph"),
        "interest_profile": enriched.get("interest_profile"),
        "engagement": enriched.get("engagement"),
        "highlights": enriched.get("highlights"),
        "chrono_timeline": enriched.get("chrono_timeline"),
    }
    msg_repo.add_message(conv_id, "ai", ai_msg, case_id=state.case_id, metadata=msg_meta, db=db)
    conv_repo.update(conv_id, {"phase": "done"})

    res = _build_state_response(state, message=ai_msg)
    res["phase"] = "done"
    res["activity"] = enriched.get("activity", [])
    res["suggested_followups"] = enriched.get("suggested_followups", [])
    res["clues"] = enriched.get("clues", [])
    return res


@router.get("/ig/health", response_model=dict[str, Any])
async def get_ig_account_health() -> dict[str, Any]:
    """Return live Instagram rate-limit quota and cooldown countdown."""
    from app.core.ig_rate_guard import ig_rate_guard
    return ig_rate_guard.get_health_status()


class IgAutoCollectRequest(BaseModel):
    username: str
    conversation_id: str | None = None
    max_following_pages: int = 12
    max_followers_pages: int = 8


@router.post("/ig/auto_collect", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def auto_collect_ig_endpoint(
    req: IgAutoCollectRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Launch automated headless Chromium (Playwright) with the saved sessionid
    to collect full Instagram OSINT safely with rate-guard cooldown protection.
    """
    from app.core.ig_playwright_collector import collect_instagram_via_playwright
    from app.core.ig_rate_guard import ig_rate_guard
    from app.core.instagram_collector_ingest import ingest_browser_collected_instagram_data

    clean_user = (req.username or "").strip().lstrip("@")
    if not clean_user:
        raise HTTPException(status_code=400, detail="Target username is required")

    try:
        raw_payload = await collect_instagram_via_playwright(
            clean_user,
            max_following_pages=req.max_following_pages,
            max_followers_pages=req.max_followers_pages,
        )
    except RuntimeError as rate_exc:
        raise HTTPException(status_code=429, detail=str(rate_exc))
    except ValueError as cfg_exc:
        raise HTTPException(status_code=400, detail=str(cfg_exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Playwright collection error: {exc}")

    enriched = await ingest_browser_collected_instagram_data(raw_payload)
    res = _persist_ig_collector_result(
        enriched,
        req.conversation_id,
        db,
        request,
        source_label="Auto Stealth Browser",
    )
    res["ig_health"] = ig_rate_guard.get_health_status()
    return res


@router.post("/ingest-ig-collector", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def ingest_ig_collector_endpoint(
    req: IgCollectorIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Ingests browser-collected Instagram JSON (following, tagged posts, comments,
    highlights) captured inside the user's real browser session without risking
    server-side cookie bans, then runs full AI enrichment and returns UI cards.
    """
    from app.core.instagram_collector_ingest import ingest_browser_collected_instagram_data

    if not req.collector_data or not isinstance(req.collector_data, dict):
        raise HTTPException(status_code=400, detail="collector_data JSON object is required")

    enriched = await ingest_browser_collected_instagram_data(req.collector_data)
    return _persist_ig_collector_result(enriched, req.conversation_id, db, request)


@router.post("/conversations/{conversation_id}/approve", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def approve_and_execute_plan(
    conversation_id: str,
    req: ApprovePlanRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    One-time plan approval gate.  On approval, the ReAct loop runs synchronously
    and returns the completed state.  On rejection, the conversation returns to idle.
    """
    state = _get_or_restore_conversation(conversation_id, db, request)

    if not state.investigation_plan:
        raise HTTPException(status_code=400, detail="No active plan to approve.")

    if not req.approved:
        state.status = "idle"
        state.investigation_plan = None
        msg = "Investigation cancelled. Send new clues to start again."
        msg_repo.add_message(conversation_id, "ai", msg)
        conv_repo.update(conversation_id, {"phase": "idle"})
        return _build_state_response(state, message=msg)

    state.investigation_plan.approved = True
    state.status = "running"
    conv_repo.update(conversation_id, {"phase": "running"})

    audit_repo.log_event(
        "plan_approved",
        conversation_id=conversation_id,
        details=f"Steps: {len(state.investigation_plan.steps)}",
    )

    async for event in execute_chat_agent_loop(db, state):
        # Events are consumed internally; state.activity_log is updated in-place
        if event.get("event_type") == "report_ready":
            # final_report is stored as a markdown string in the model
            state.final_report = event.get("report_markdown") or ""
            state.status = "done"

    # ── Gemini AI Post-Execution Synthesis ────────────────────────────────────
    # After tools ran, compile what was actually found and ask Gemini to
    # produce a real investigative analysis — not just methodology text.
    clue_summary = ", ".join(
        f"{c.type}:{c.raw_value}" for c in state.extracted_clues if c.safe_to_process
    )

    # Build a rich digest of tool results for Gemini context
    tool_result_lines: list[str] = []
    for step in state.completed_steps:
        tool_name = step.get("tool_name", "unknown")
        status = step.get("status", "unknown")
        ev_count = step.get("evidence_count", 0)
        tool_result_lines.append(f"- {tool_name}: status={status}, evidence_items={ev_count}")

    # Collect actual evidence records from the database for full factual grounding
    evidence_records = (
        db.query(Evidence).filter(Evidence.case_id == state.case_id).all()
        if state.case_id
        else []
    )
    evidence_lines: list[str] = []
    for ev in evidence_records[:20]:
        title = ev.title or "Untitled finding"
        url = ev.source_url or "N/A"
        excerpt = (ev.snippet_or_excerpt or "")[:220].replace("\n", " ")
        confidence = ev.confidence or "low"
        evidence_lines.append(f"- [{ev.source_type} | {confidence}] {title} | Source: {url}\n  Excerpt: {excerpt}")
    # Collect activity timeline details
    activity_details: list[str] = []
    for act in state.activity_log:
        label = act.get("label", "")
        badge = act.get("badge", "")
        detail = act.get("detail", "")
        if label:
            activity_details.append(f"  [{badge}] {label} — {detail}")

    tool_digest = "\n".join(tool_result_lines) or "No tools returned results."
    activity_digest = "\n".join(activity_details) or "No activity recorded."
    evidence_digest = "\n".join(evidence_lines) or "No specific evidence records registered."

    gemini_synthesis_prompt = (
        f"You are OsintGpt, an elite cyber intelligence analyst synthesizing findings for target(s): {clue_summary}\n\n"
        f"AUTOMATED TOOL EXECUTION RESULTS:\n{tool_digest}\n\n"
        f"REAL EVIDENCE COLLECTED FROM TOOLS:\n{evidence_digest}\n\n"
        f"ACTIVITY TIMELINE:\n{activity_digest}\n\n"
        "Generate an ultra-crisp, high-density, no-BS intelligence analysis. Follow these rules STRICTLY:\n"
        "- DO NOT write any intro sentence ('This report synthesizes...', 'Here is the summary...', etc.). Start immediately with the first heading.\n"
        "- DO NOT write 'Analyst Note', 'Risk Score', 'Fraud Risk', 'Threat Indicators', or 'Credibility Assessment'.\n"
        "- DO NOT write legal disclaimers, next steps, safe steps, or advice ('Consult counsel', 'Future monitoring should focus on...', 'Human verification required', etc.).\n"
        "- Cover ALL target types provided (Phone, Email, Username):\n"
        "  1. 📱 **Telecom & Phone Data**: State exact Carrier, Circle/Region, Line Type, and active WhatsApp status.\n"
        "  2. 📧 **Email Footprint**: State provider, registered platforms (Holehe), and breach references.\n"
        "  3. 👤 **Social & Code Profiles**: List confirmed accounts with direct URLs and platform names.\n"
        "  4. 🔗 **Identity Correlation Links**: Explicitly highlight any confirmed cross-links (e.g. Instagram password-recovery phone/email matching target phone/email, or email prefix deriving target handles).\n"
        "- Keep it sharp, clean, high-impact Markdown bullet points only."
    )

    ai_synthesis = await generate_gemini_chat_response(
        gemini_synthesis_prompt, timeout_seconds=15.0, purpose="orchestrator"
    )

    # Append the AI synthesis to the final report
    if ai_synthesis and not ai_synthesis.startswith("Hello! I am **OsintGpt**"):
        synthesis_section = (
            "\n\n---\n\n## 🤖 AI Investigative Analysis\n\n"
            + ai_synthesis
        )
        if state.final_report:
            state.final_report = state.final_report + synthesis_section
        else:
            state.final_report = (
                f"# Investigation Report\n\nTarget clues: `{clue_summary}`\n"
                + synthesis_section
            )
        msg_repo.add_message(conversation_id, "ai", ai_synthesis)

    # Persist final state
    conv_repo.update(
        conversation_id,
        {
            "phase": state.status,
            "activity": getattr(state, "activity_log", []),
            "report": state.final_report,
        },
    )

    if state.final_report:
        audit_repo.log_event("investigation_complete", conversation_id=conversation_id)

    return _build_state_response(
        state, message=ai_synthesis or ("Investigation complete." if state.final_report else None)
    )


@router.get("/conversations/{conversation_id}/status", response_model=dict[str, Any])
def get_conversation_status(
    conversation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Polling endpoint — returns current phase, activity timeline, and report if done.
    Used by the JS client every ~1800 ms while the agent is running.
    """
    state = _get_or_restore_conversation(conversation_id, db, request)
    return _build_state_response(state)



@router.get("/conversations/{conversation_id}", response_model=dict[str, Any])
def get_conversation_state(
    conversation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Poll the current state and activity log of a conversation."""
    state = _get_or_restore_conversation(conversation_id, db, request)
    return _build_state_response(state)


@router.post("/conversations/{conversation_id}/stop", response_model=dict[str, Any])
def stop_investigation(
    conversation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """User-triggered stop button — immediately pause any running investigation."""
    state = _get_or_restore_conversation(conversation_id, db, request)
    state.stop_requested = True
    state.status = "idle"
    msg_repo.add_message(conversation_id, "system", "Investigation stopped by user.")
    conv_repo.update(conversation_id, {"phase": "idle"})
    audit_repo.log_event("investigation_stopped", conversation_id=conversation_id, actor="user")
    return {"conversation_id": conversation_id, "phase": "idle"}


@router.post("/conversations/{conversation_id}/attachments", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def attach_file(
    conversation_id: str,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Attach a file (image or document) for 100% local, client-controlled analysis.
    The file is saved to the local attachments directory and analyzed with local tools.
    """
    state = _get_or_restore_conversation(conversation_id, db, request)

    allowed_types = {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
        "application/pdf",
    }
    max_bytes = 10 * 1024 * 1024

    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Unsupported file type.")

    content = await file.read()
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB limit.")

    # Compute hashes locally
    sha256_hex = hashlib.sha256(content).hexdigest()

    # Attempt EXIF extraction
    exif_data: dict[str, Any] = {}
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS

        img = Image.open(io.BytesIO(content))
        raw_exif = img._getexif()  # type: ignore[attr-defined]
        if raw_exif:
            for tag_id, value in raw_exif.items():
                tag = TAGS.get(tag_id, str(tag_id))
                if isinstance(value, (str, int, float)):
                    exif_data[tag] = value
    except Exception:
        pass  # EXIF unavailable

    # Attempt OCR
    ocr_text = ""
    try:
        import pytesseract
        from PIL import Image as PILImage

        img_ocr = PILImage.open(io.BytesIO(content))
        ocr_text = pytesseract.image_to_string(img_ocr)[:500]
    except Exception:
        pass

    analysis: dict[str, Any] = {
        "filename": file.filename or "attachment",
        "size_bytes": len(content),
        "sha256": sha256_hex,
        "exif": exif_data,
        "ocr_preview": ocr_text.strip() if ocr_text else None,
    }

    # If GPS info found in EXIF, add as a clue (stored as a note type)
    if "GPSInfo" in exif_data:
        state.extracted_clues.append(
            ExtractedClue(
                type="note",
                raw_value=str(exif_data["GPSInfo"]),
                normalized_value=str(exif_data["GPSInfo"]),
                rationale="GPS coordinates extracted from image EXIF (local-only)",
            )
        )

    msg_content = (
        f"**[FILE ANALYSIS COMPLETE]** — `{analysis['filename']}`\n"
        f"SHA-256: `{sha256_hex[:16]}…`\n"
        + (f"EXIF fields found: {len(exif_data)}\n" if exif_data else "No EXIF data.\n")
        + (f"OCR preview: _{ocr_text[:120].strip()}_" if ocr_text else "")
    )
    msg_repo.add_message(conversation_id, "ai", msg_content, message_type="file_analysis")
    audit_repo.log_event(
        "file_attached", conversation_id=conversation_id, details=f"sha256={sha256_hex[:16]}"
    )

    return {
        "conversation_id": conversation_id,
        "phase": state.status,
        "message": msg_content,
        "file_analysis": analysis,
    }


@router.post("/conversations/{conversation_id}/export", response_model=dict[str, Any])
def export_report(
    conversation_id: str,
    req: ExportRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Export the final investigation report.
    Supports 'markdown', 'json', and 'copy' (plain text summary) formats.
    """
    doc = _assert_conversation_access(conversation_id, request, db)
    state = _ACTIVE_CONVERSATIONS.get(conversation_id)

    # Try to get from repository if state expired
    report_data: dict[str, Any] = {}
    if state and state.final_report:
        # final_report is a markdown string; build report dict for the UI
        report_data = {
            "summary": f"Investigation complete. {len(state.evidence_ids)} item(s) collected.",
            "markdown": state.final_report,
        }
    else:
        if doc and doc.get("report"):
            report_data = doc["report"]

    # Fall back to Case-based report
    case_id = state.case_id if state else None
    if not report_data and case_id:
        case = db.query(Case).filter(Case.id == case_id).first()
        if case:
            if req.format == "json":
                return {"content": json.dumps(generate_json_report(case), indent=2)}
            return {"content": generate_markdown_report(case)}

    if not report_data:
        raise HTTPException(status_code=404, detail="No report available for this conversation.")

    if req.format == "html":
        case_obj = db.query(Case).filter(Case.id == case_id).first() if case_id else None
        if not case_obj:
            case_obj = Case(id=0, title="Investigation Dossier")
        content = generate_html_dossier(case_obj, custom_markdown=report_data.get("markdown") or report_data.get("summary"))
    elif req.format == "json":
        content = json.dumps(report_data, indent=2, default=str)
    elif req.format == "copy":
        content = report_data.get("markdown") or report_data.get("summary", "No summary available.")
    else:
        # Markdown export
        content = report_data.get("markdown")
        if not content:
            lines = [
                "# OsintGpt Investigation Report",
                f"\n## Summary\n{report_data.get('summary', '')}",
                f"\n## Evidence\n{report_data.get('evidence_summary', '')}",
                f"\n## Limitations\n{report_data.get('limitations', '')}",
                f"\n## Next Steps\n{report_data.get('next_steps', '')}",
                "\n---\n**Disclaimer:** Public sources only. Findings require human review.",
            ]
            content = "\n".join(lines)

    audit_repo.log_event(
        "report_exported", conversation_id=conversation_id, details=f"format={req.format}"
    )
    return {"content": content, "format": req.format}


@router.get("/conversations/{conversation_id}/history", response_model=dict[str, Any])
def get_conversation_history(
    conversation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve full chronological chat history, branches, and clues from SQLite."""
    state = _get_or_restore_conversation(conversation_id, db, request)
    messages = msg_repo.list_by_conversation(conversation_id)
    branches = (
        db.query(InvestigationBranch)
        .filter(InvestigationBranch.case_id == state.case_id)
        .order_by(InvestigationBranch.id.asc())
        .all()
    )

    return {
        "conversation_id": conversation_id,
        "case_id": state.case_id,
        "status": state.status,
        "messages": messages,
        "clues": [_clue_to_dict(c) for c in state.extracted_clues if c.safe_to_process],
        "branches": [
            {
                "branch_id": b.branch_id,
                "parent_branch_id": b.parent_branch_id,
                "entity_value": b.entity_value,
                "entity_type": b.entity_type,
                "action": b.action,
                "objective": b.objective,
                "reason": b.reason,
                "depth": b.depth,
                "status": b.status,
            }
            for b in branches
        ],
    }


@router.get("/pivot/{username}", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def get_multi_platform_pivot(username: str) -> dict[str, Any]:
    """Sweeps 10+ public platforms for the given handle."""
    return await probe_multi_platform_profiles(username)


@router.post("/correlate", response_model=dict[str, Any], dependencies=[Depends(rate_limit_expensive)])
async def correlate_targets_endpoint(
    req: CorrelateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Correlates two targets across historical data owned by this workspace."""
    data_a: dict[str, Any] = {}
    data_b: dict[str, Any] = {}
    t_a = req.target_a.strip().lstrip("@").lower()
    t_b = req.target_b.strip().lstrip("@").lower()
    req_ws = get_workspace_id(request)
    is_prod = getattr(settings, "APP_ENV", "development").lower() == "production"
    enforce = getattr(settings, "ENFORCE_WORKSPACE_ISOLATION", True)

    for cid, st in _ACTIVE_CONVERSATIONS.items():
        if enforce:
            doc = conv_repo.get_by_id(cid, db=db)
            doc_ws = doc.get("workspace_id") if doc else None
            if (is_prod and doc_ws != req_ws) or (doc_ws is not None and doc_ws != req_ws):
                continue
        for c in st.extracted_clues:
            val = (c.normalized_value or c.raw_value).strip().lstrip("@").lower()
            if val == t_a:
                data_a["chrono_timeline"] = getattr(st, "last_chrono_timeline", None)
                data_a["engagement"] = getattr(st, "last_engagement", None)
            elif val == t_b:
                data_b["chrono_timeline"] = getattr(st, "last_chrono_timeline", None)
                data_b["engagement"] = getattr(st, "last_engagement", None)

    return correlate_two_targets(req.target_a, req.target_b, data_a, data_b)
