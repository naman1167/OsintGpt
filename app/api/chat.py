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

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.chat_agent import (
    ExtractedClue,
    InvestigationChatState,
    _normalize_clue_value,
    build_investigation_plan,
    execute_chat_agent_loop,
    extract_clues_from_text,
)
from app.core.gemini_chat import (
    gemini_reason_and_extract,
    generate_gemini_chat_response,
)
from app.db import get_db
from app.models import Case, Evidence, TargetInput
from app.reports.exporter import generate_json_report, generate_markdown_report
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


class ApprovePlanRequest(BaseModel):
    approved: bool = True
    search_depth: int = 1


class ExportRequest(BaseModel):
    format: str = Field("markdown", description="markdown | json | copy")


class OsintgramActionRequest(BaseModel):
    command: str = Field(..., description="info | propic | captions | hashtags | photos | exit")
    username: str | None = None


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

    # Check for Instagram clues to attach Osintgram Command Hub (strictly for Instagram)
    ig_target = None
    all_clues = clues if clues is not None else state.extracted_clues
    is_ig_session = getattr(state, "primary_vector", "") == "instagram"

    for c in all_clues:
        if c.type == "url" and "instagram.com" in c.raw_value:
            parts = [p for p in c.raw_value.split("instagram.com/")[-1].strip("/").split("/") if p]
            if parts:
                ig_target = parts[0]
                break
        elif getattr(c, "platform", None) == "instagram" and c.safe_to_process:
            ig_target = c.normalized_value or c.raw_value
            break
        elif is_ig_session and c.type in ("username", "display_name") and c.safe_to_process:
            ig_target = c.normalized_value or c.raw_value
            break

    if ig_target:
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


def _get_or_restore_conversation(conversation_id: str, db: Session) -> InvestigationChatState:
    """Finds or seamlessly rehydrates an active conversation state."""
    if conversation_id in _ACTIVE_CONVERSATIONS:
        return _ACTIVE_CONVERSATIONS[conversation_id]

    doc = conv_repo.get_by_id(conversation_id)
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
    _ACTIVE_CONVERSATIONS[conversation_id] = state
    return state


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.post("/conversations", response_model=dict[str, Any])
async def start_conversation(
    req: StartConversationRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Start a new conversational investigation session.

    1. Creates a backing SQLite Case record for evidence/audit continuity.
    2. Persists a Conversation document via the repository layer.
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

    # Persist to repository — use agent's conversation_id as the document key
    conv_repo._mem_store[state.conversation_id] = {
        "conversation_id": state.conversation_id,
        "title": req.title,
        "purpose": req.purpose,
        "initial_message": req.initial_message,
        "status": "active",
        "phase": "extracting",
        "created_at": state.created_at,
        "updated_at": state.created_at,
        "clues": [],
        "plan": None,
        "activity": [],
        "report": None,
    }
    # If MongoDB is available, persist there too
    try:
        from app.storage.mongodb import is_available

        if is_available():
            conv_repo.create(
                title=req.title,
                purpose=req.purpose,
                initial_message=req.initial_message,
            )
            conv_repo.update(state.conversation_id, {"conversation_id": state.conversation_id})
    except Exception:
        pass  # in-memory store is already set above

    # Log audit
    audit_repo.log_event(
        "conversation_created",
        conversation_id=state.conversation_id,
        details=f"Case #{case.id}: '{req.title}'",
    )
    msg_repo.add_message(state.conversation_id, "user", req.initial_message, message_type="initial")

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


@router.post("/conversations/{conversation_id}/messages", response_model=dict[str, Any])
async def send_user_message(
    conversation_id: str,
    req: ContinueMessageRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Continue an existing conversation with follow-up clues or instructions.
    Re-runs extraction and rebuilds the investigation plan.
    Supports direct Osintgram commands (info, propic, captions, hashtags, photos, exit).
    """
    state = _get_or_restore_conversation(conversation_id, db)

    msg_repo.add_message(conversation_id, "user", req.content)

    # 1. Check for Osintgram command interception (only for Instagram sessions)
    clean_text = req.content.strip().lower()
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

    # 2. Reason over follow-up message using Gemini Brain
    history = [
        {"role": m.get("role", "user"), "content": m.get("content", "")}
        for m in msg_repo.list_by_conversation(conversation_id)[-6:]
    ]
    reasoning = await gemini_reason_and_extract(req.content, conversation_history=history)
    is_investigation = reasoning.get("is_investigation", False)
    conversational_reply = reasoning.get("conversational_reply", "")
    new_vector = reasoning.get("primary_vector")

    objective, clues = extract_clues_from_text(req.content)

    # Merge Gemini-extracted entities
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

    if new_vector == "instagram":
        for c in clues:
            if c.type == "username" and not c.platform:
                c.platform = "instagram"

    # Merge new clues with existing state
    existing_norms = {c.normalized_value for c in state.extracted_clues}
    new_safe = [c for c in clues if c.safe_to_process and c.normalized_value not in existing_norms]
    rejected = [c.raw_value for c in clues if not c.safe_to_process]

    # If user message is conversational and adds no new concrete clues:
    if not new_safe and (not is_investigation or new_vector == "general"):
        ai_reply = conversational_reply or await generate_gemini_chat_response(
            req.content, conversation_history=history
        )
        msg_repo.add_message(conversation_id, "ai", ai_reply)
        return _build_state_response(state, clues=[], rejected=rejected, message=ai_reply)

    # If new clues were discovered
    if new_safe:
        state.extracted_clues.extend(new_safe)
        if new_vector and new_vector != "general":
            state.primary_vector = new_vector

        for c in new_safe:
            c_hash = hashlib.sha256(c.normalized_value.encode()).hexdigest()
            existing = (
                db.query(TargetInput)
                .filter(TargetInput.case_id == state.case_id, TargetInput.sha256 == c_hash)
                .first()
            )
            if not existing:
                db.add(
                    TargetInput(
                        case_id=state.case_id,
                        type=c.type,
                        original_value=c.raw_value,
                        normalized_value=c.normalized_value,
                        sha256=c_hash,
                    )
                )
        db.commit()

    all_safe = [c for c in state.extracted_clues if c.safe_to_process]
    if all_safe:
        plan = build_investigation_plan(
            state.user_objective, all_safe, max_budget=state.query_budget
        )
        state.investigation_plan = plan
        state.status = "approval"

        if new_safe:
            clues_text = ", ".join([f"`{c.raw_value}` ({c.type})" for c in new_safe])
            ai_msg = (
                f"{conversational_reply}\n\n"
                f"Naye clue(s) add ho gaye hain: {clues_text}.\n\n"
                "Updated investigation plan neeche ready hai. Approve karke scan start kar sakte ho."
            )
        else:
            ai_msg = (
                f"{conversational_reply}\n\n"
                "Aap current investigation plan approve kar sakte ho ya aur clues provide kar sakte ho."
            )

        msg_repo.add_message(conversation_id, "ai", ai_msg)
        return _build_state_response(state, clues=all_safe, rejected=rejected, message=ai_msg)

    # General chat response
    ai_reply = conversational_reply or await generate_gemini_chat_response(
        req.content, conversation_history=history
    )
    msg_repo.add_message(conversation_id, "ai", ai_reply)
    return _build_state_response(state, clues=[], rejected=rejected, message=ai_reply)


@router.post("/conversations/{conversation_id}/osintgram", response_model=dict[str, Any])
async def execute_osintgram_endpoint(
    conversation_id: str,
    req: OsintgramActionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Dedicated endpoint to execute 1-click interactive Osintgram actions.
    """
    state = _get_or_restore_conversation(conversation_id, db)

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


@router.post("/conversations/{conversation_id}/approve", response_model=dict[str, Any])
async def approve_and_execute_plan(
    conversation_id: str,
    req: ApprovePlanRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    One-time plan approval gate.  On approval, the ReAct loop runs synchronously
    and returns the completed state.  On rejection, the conversation returns to idle.
    """
    state = _get_or_restore_conversation(conversation_id, db)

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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Polling endpoint — returns current phase, activity timeline, and report if done.
    Used by the JS client every ~1800 ms while the agent is running.
    """
    state = _get_or_restore_conversation(conversation_id, db)
    return _build_state_response(state)



@router.get("/conversations/{conversation_id}", response_model=dict[str, Any])
def get_conversation_state(
    conversation_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Poll the current state and activity log of a conversation."""
    state = _get_or_restore_conversation(conversation_id, db)
    return _build_state_response(state)


@router.post("/conversations/{conversation_id}/stop", response_model=dict[str, Any])
def stop_investigation(
    conversation_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """User-triggered stop button — immediately pause any running investigation."""
    state = _get_or_restore_conversation(conversation_id, db)
    state.stop_requested = True
    state.status = "idle"
    msg_repo.add_message(conversation_id, "system", "Investigation stopped by user.")
    conv_repo.update(conversation_id, {"phase": "idle"})
    audit_repo.log_event("investigation_stopped", conversation_id=conversation_id, actor="user")
    return {"conversation_id": conversation_id, "phase": "idle"}


@router.post("/conversations/{conversation_id}/attachments", response_model=dict[str, Any])
async def attach_file(
    conversation_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Attach a file (image or document) for 100% local, client-controlled analysis.
    The file is saved to the local attachments directory and analyzed with local tools.
    """
    state = _get_or_restore_conversation(conversation_id, db)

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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Export the final investigation report.
    Supports 'markdown', 'json', and 'copy' (plain text summary) formats.
    """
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
        doc = conv_repo.get_by_id(conversation_id)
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

    if req.format == "json":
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


@router.get("/conversations/{conversation_id}", response_model=dict[str, Any])
def get_conversation(conversation_id: str) -> dict[str, Any]:
    """Retrieve full conversation state."""
    state = _ACTIVE_CONVERSATIONS.get(conversation_id)
    if state:
        return _build_state_response(state)
    doc = conv_repo.get_by_id(conversation_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return doc
