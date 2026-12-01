import datetime
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, Form, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api.chat import router as chat_router
from app.api.endpoints import (
    delete_case,
    execute_investigation,
    reject_evidence_endpoint,
    verify_evidence_endpoint,
)
from app.api.endpoints import router as api_router
from app.api.scan import router as scan_router
from app.config import settings
from app.core.security import (
    apply_security_headers,
    bind_ig_session_context,
    bind_workspace_cookie,
    require_admin,
    reset_ig_session_context,
    set_workspace_cookie_on_response,
)
from app.db import get_db, init_db
from app.evidence.store import log_audit
from app.models import AuditLog, Case, TargetInput
from app.normalizers.username import normalize_general_input, normalize_username_info
from app.tools.manual_provider import generate_google_search_link, generate_search_queries

# Bootstrap database tables
init_db()

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Argus — Cyber Intelligence Engine",
    description="Defensive, public-source online OSINT investigation assistant",
    version="0.1.0",
)

# Optional CORS whitelist when explicitly configured
_cors_origins = [o.strip() for o in (getattr(settings, "CORS_ALLOWED_ORIGINS", "") or "").split(",") if o.strip()]
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def security_and_workspace_middleware(request: Request, call_next) -> Response:
    """Attach signed per-visitor workspace cookie, isolated IG context, and security headers."""
    ws_id, should_set_cookie = bind_workspace_cookie(request)
    request.state.workspace_id = ws_id
    ig_ctx_token = bind_ig_session_context(ws_id)
    try:
        response = await call_next(request)
    finally:
        reset_ig_session_context(ig_ctx_token)

    if should_set_cookie:
        set_workspace_cookie_on_response(request, response, ws_id)
    apply_security_headers(response)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response

# Serve static assets
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Register API Routers
app.include_router(api_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(scan_router)

# Set up templates
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Register global helper functions in Jinja2 env
templates.env.globals["get_username_info"] = normalize_username_info
templates.env.globals["get_queries"] = generate_search_queries
templates.env.globals["google_link"] = generate_google_search_link
templates.env.globals["active_provider"] = settings.SEARCH_PROVIDER


# --- UI Consent Gate Middleware Helper (Bypassed: Direct Chat Access) ---
def check_consent(consent_granted: str | None = None) -> bool:
    return True


# --- UI Routes ---


@app.get("/favicon.ico", include_in_schema=False)
def favicon_route() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/", response_class=HTMLResponse)
def root_route() -> RedirectResponse:
    return RedirectResponse(url="/chat", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/chat", response_class=HTMLResponse)
def chat_route(request: Request) -> Response:
    return templates.TemplateResponse(request, "chat.html", {"active_page": "chat"})


@app.get("/welcome", response_class=HTMLResponse)
def welcome_route() -> RedirectResponse:
    return RedirectResponse(url="/chat", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/consent")
def process_consent() -> RedirectResponse:
    return RedirectResponse(url="/chat", status_code=status.HTTP_303_SEE_OTHER)


# ── Admin / Debug routes (available at /admin/* in all environments) ──────────
# These routes expose the legacy case dashboard, catalogue, and case details.
# They are retained for audit and debugging purposes only and are NOT linked
# from the primary UI. In production, gate these with additional auth.


@app.get("/admin/dashboard", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def admin_dashboard_route(
    request: Request, db: Session = Depends(get_db)
) -> Response:
    cases = db.query(Case).filter(Case.status != "deleted").all()
    audit_logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(50).all()
    return templates.TemplateResponse(
        request, "dashboard.html", {"cases": cases, "audit_logs": audit_logs}
    )


# Legacy redirect for bookmarks
@app.get("/dashboard", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def dashboard_redirect() -> RedirectResponse:
    return RedirectResponse(url="/admin/dashboard", status_code=status.HTTP_301_MOVED_PERMANENTLY)


@app.get("/admin/catalogue", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def admin_catalogue_route(
    request: Request,
    category: str | None = None,
    integration_type: str | None = "verified_adapter",
    risk_level: str | None = None,
    free_tier_status: str | None = None,
) -> Response:
    from app.catalogue.tool_catalogue import filter_catalogue_entries
    from app.tools.registry import OSINT_ADAPTERS

    effective_tier = integration_type if integration_type else "verified_adapter"

    entries = filter_catalogue_entries(
        category=category,
        integration_type=effective_tier,
        risk_level=risk_level,
        free_tier_status=free_tier_status,
    )
    if effective_tier == "verified_adapter":
        entries = [
            e
            for e in entries
            if e.name in OSINT_ADAPTERS
            or e.name in ("google_cse", "mock_search", "manual_search")
        ]

    # Dynamically extract categories present in available verified entries
    all_verified = filter_catalogue_entries(integration_type="verified_adapter")
    categories = sorted({e.category for e in all_verified})

    return templates.TemplateResponse(
        request,
        "catalogue.html",
        {
            "entries": entries,
            "categories": categories,
            "selected_category": category,
            "selected_integration_type": effective_tier,
            "selected_risk_level": risk_level,
            "selected_free_tier": free_tier_status,
        },
    )


@app.get("/catalogue", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def catalogue_redirect() -> RedirectResponse:
    return RedirectResponse(url="/admin/catalogue", status_code=status.HTTP_301_MOVED_PERMANENTLY)


@app.get("/admin/cases/new", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def admin_new_case_route(request: Request) -> Response:
    return templates.TemplateResponse(request, "new_case.html", {})


@app.get("/cases/new", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def new_case_redirect() -> RedirectResponse:
    return RedirectResponse(url="/admin/cases/new", status_code=status.HTTP_301_MOVED_PERMANENTLY)


@app.post("/cases/new", dependencies=[Depends(require_admin)])
def handle_new_case(
    title: str = Form(...),
    purpose: str = Form(...),
    notes: str | None = Form(None),
    retention_days: int = Form(30),
    authorization_acknowledged: bool = Form(False),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if not authorization_acknowledged:
        return RedirectResponse(url="/cases/new?error=auth", status_code=status.HTTP_303_SEE_OTHER)

    retention_date = datetime.datetime.utcnow() + datetime.timedelta(days=retention_days)

    db_case = Case(
        title=title,
        purpose=purpose,
        authorization_acknowledged=authorization_acknowledged,
        notes=notes,
        retention_until=retention_date,
        status="active",
    )
    db.add(db_case)
    db.commit()
    db.refresh(db_case)

    log_audit(db, "case_created", f"Created case #{db_case.id}: '{db_case.title}' via UI")
    return RedirectResponse(url=f"/cases/{db_case.id}", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/cases/{case_id}", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def case_detail_route(
    case_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(request, "case_detail.html", {"case": db_case})


@app.post("/cases/{case_id}/inputs", dependencies=[Depends(require_admin)])
def handle_add_input(
    case_id: int,
    type: str = Form(...),
    original_value: str = Form(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    # Verify case exists
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    # Perform same API validation
    import hashlib

    normalized = normalize_general_input(type, original_value)
    if not normalized:
        return RedirectResponse(
            url=f"/cases/{case_id}?error=norm", status_code=status.HTTP_303_SEE_OTHER
        )

    # Safety checks
    lower_val = original_value.lower()
    for pattern in ["password", "cookie", "session", "otp", "token"]:
        if pattern in lower_val or pattern in type.lower():
            return RedirectResponse(
                url=f"/cases/{case_id}?error=safety", status_code=status.HTTP_303_SEE_OTHER
            )

    val_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    existing = (
        db.query(TargetInput)
        .filter(TargetInput.case_id == case_id, TargetInput.sha256 == val_hash)
        .first()
    )

    if not existing:
        db_input = TargetInput(
            case_id=case_id,
            type=type,
            original_value=original_value,
            normalized_value=normalized,
            sha256=val_hash,
        )
        db.add(db_input)
        db.commit()
        log_audit(
            db, "target_input_added", f"Added target input '{type}' for case #{case_id} via UI"
        )

    return RedirectResponse(url=f"/cases/{case_id}", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/cases/{case_id}/run", dependencies=[Depends(require_admin)])
async def handle_run_orchestrator(case_id: int, db: Session = Depends(get_db)) -> RedirectResponse:
    await execute_investigation(case_id, db)
    return RedirectResponse(url=f"/cases/{case_id}", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/cases/{case_id}/verify/{evidence_id}", dependencies=[Depends(require_admin)])
def handle_verify_evidence(
    case_id: int, evidence_id: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    verify_evidence_endpoint(case_id, evidence_id, db)
    return {"status": "success"}


@app.post("/cases/{case_id}/reject/{evidence_id}", dependencies=[Depends(require_admin)])
def handle_reject_evidence(
    case_id: int, evidence_id: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    reject_evidence_endpoint(case_id, evidence_id, db)
    return {"status": "success"}


@app.delete("/cases/{case_id}", dependencies=[Depends(require_admin)])
def handle_delete_case(case_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    delete_case(case_id, db)
    return {"status": "success"}


@app.get("/cases/{case_id}/report", dependencies=[Depends(require_admin)])
def handle_download_report(
    case_id: int, format: str = "markdown", db: Session = Depends(get_db)
) -> Response:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    from app.reports.exporter import generate_markdown_report

    content = generate_markdown_report(db_case)

    response = Response(content=content, media_type="text/markdown")
    response.headers["Content-Disposition"] = f"attachment; filename=case_{case_id}_report.md"
    return response


@app.get("/help", response_class=HTMLResponse)
def help_route(request: Request) -> Response:
    return templates.TemplateResponse(request, "help.html", {})
