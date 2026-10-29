"""
PhoneInfoga Adapter and Integration Test Suite.

Verifies:
1. Tool Registry & Discovery
2. Availability & Configuration Gates
3. Input Normalization & Rejection
4. Subprocess Execution & Mocking (Success, Timeout, Error, Rate Limiting, Text Fallback)
5. Structured Findings & Evidence Ingestion
6. Provenance, Masking & Confidence Ceilings
7. Agent Function-Calling Validation
8. Autonomous Branching Engine Compatibility
"""

import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.orm import Session

from app.catalogue.tool_catalogue import get_all_catalogue_entries
from app.config import settings
from app.core.branch_validator import validate_branch_proposal
from app.core.branching_engine import execute_investigation_branch
from app.core.evidence_ingest import ingest_tool_output_to_evidence
from app.core.gemini_tools import get_enabled_tool_declarations, validate_gemini_tool_call
from app.models import Case, Evidence, InvestigationBranch, TargetInput, ToolRun
from app.schemas import BranchProposal
from app.tools.adapters.phoneinfoga_adapter import PhoneInfogaAdapter, _normalize_phone_number
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import OSINT_ADAPTERS, get_osint_tool_provider, get_osint_tools_summary

MOCK_PHONEINFOGA_JSON = json.dumps(
    {
        "valid": True,
        "localFormat": "06502530000",
        "internationalFormat": "+1 650-253-0000",
        "countryCode": "US",
        "country": "United States",
        "location": "Mountain View, CA",
        "carrier": "Google Voice",
        "lineType": "VOIP",
        "scanners": {
            "googlesearch": {
                "results": [
                    {
                        "title": "Public Business Directory Mention",
                        "link": "https://example.com/directory/sample-entry",
                    },
                    {
                        "title": "Public Forum Post",
                        "link": "https://example.org/forum/post/123",
                    },
                ]
            },
            "numverify": {
                "results": [
                    {
                        "title": "Numverify Lookup Check",
                        "link": "https://numverify.com",
                    }
                ]
            },
        },
    }
)


# ============================================================================
# 1. REGISTRY & CATALOGUE DISCOVERY
# ============================================================================


def test_phoneinfoga_is_registered() -> None:
    assert "phoneinfoga" in OSINT_ADAPTERS
    provider = get_osint_tool_provider("phoneinfoga")
    assert provider is not None
    assert isinstance(provider, PhoneInfogaAdapter)
    assert provider.metadata.name == "phoneinfoga"
    assert provider.metadata.supported_inputs == ["phone"]
    assert provider.metadata.risk_level == "medium"


def test_phoneinfoga_catalogue_entry() -> None:
    entries = get_all_catalogue_entries()
    phoneinfoga_entry = next((e for e in entries if e.name == "phoneinfoga"), None)
    assert phoneinfoga_entry is not None
    assert phoneinfoga_entry.integration_type == "verified_adapter"
    assert "phone" in phoneinfoga_entry.input_types
    assert "phone_metadata" in phoneinfoga_entry.output_types
    assert phoneinfoga_entry.risk_level == "medium"


def test_phoneinfoga_tools_summary_reporting() -> None:
    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
    ):
        summary = get_osint_tools_summary()
        entry = next((t for t in summary if t["name"] == "phoneinfoga"), None)
        assert entry is not None
        assert entry["enabled"] is True
        assert entry["configured"] is True
        assert entry["status"] == "configured"


# ============================================================================
# 2. AVAILABILITY & GATES
# ============================================================================


@pytest.mark.asyncio
async def test_phoneinfoga_disabled_state() -> None:
    adapter = PhoneInfogaAdapter()
    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", False),
        patch.object(settings, "ENABLE_OPTIONAL_TOOLS", False),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "disabled"
        assert "ENABLE_PHONEINFOGA=true" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_confirmation_required() -> None:
    adapter = PhoneInfogaAdapter()
    with patch.object(settings, "ENABLE_PHONEINFOGA", True):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=False)
        )
        assert out.status == "confirmation_required"
        assert "requires explicit investigator confirmation" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_missing_executable() -> None:
    adapter = PhoneInfogaAdapter()
    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "not_configured"
        assert "PHONEINFOGA_NOT_INSTALLED" in (out.error_message or "")
        assert "brew install phoneinfoga" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_health_check() -> None:
    adapter = PhoneInfogaAdapter()

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", False),
        patch.object(settings, "ENABLE_OPTIONAL_TOOLS", False),
    ):
        assert await adapter.health_check() is False

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
    ):
        assert await adapter.health_check() is True


# ============================================================================
# 3. INPUT NORMALIZATION & VALIDATION
# ============================================================================


def test_normalize_phone_number_helper() -> None:
    assert _normalize_phone_number("+1 (650) 253-0000") == "+16502530000"
    assert _normalize_phone_number("919876543210") == "+919876543210"
    assert _normalize_phone_number("+44 20 7946 0991") == "+442079460991"
    assert _normalize_phone_number("123") is None
    assert _normalize_phone_number("invalid_alphabetic") is None
    assert _normalize_phone_number("") is None


@pytest.mark.asyncio
async def test_phoneinfoga_rejects_invalid_input() -> None:
    adapter = PhoneInfogaAdapter()
    with patch.object(settings, "ENABLE_PHONEINFOGA", True):
        # Malformed alphabetic string
        out_alpha = await adapter.execute(
            OSINTToolInput(input_type="phone", value="not-a-phone", user_confirmed=True)
        )
        assert out_alpha.status == "invalid_input"

        # Too short (< 7 digits)
        out_short = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+12345", user_confirmed=True)
        )
        assert out_short.status == "invalid_input"


# ============================================================================
# 4. SUBPROCESS EXECUTION & MOCKING
# ============================================================================


@pytest.mark.asyncio
async def test_phoneinfoga_successful_execution_and_parsing() -> None:
    adapter = PhoneInfogaAdapter()

    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(
        return_value=(MOCK_PHONEINFOGA_JSON.encode("utf-8"), b"")
    )

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec,
        patch("app.tools.adapters.phoneinfoga_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )

        assert out.status == "success"
        assert mock_exec.called
        # Check command args (no shell, explicit args)
        called_args = mock_exec.call_args[0]
        assert called_args[0] == "/usr/local/bin/phoneinfoga"
        assert "scan" in called_args
        assert "-n" in called_args
        assert "+16502530000" in called_args

        # Verify evidence items
        assert len(out.evidence_items) >= 2
        # Item 1: Telecom metadata
        telecom_ev = out.evidence_items[0]
        assert telecom_ev.source_type == "phone_metadata"
        assert telecom_ev.normalized_fields["country"] == "United States"
        assert telecom_ev.normalized_fields["carrier"] == "Google Voice"
        assert telecom_ev.normalized_fields["line_type"] == "VOIP"
        assert telecom_ev.confidence == "low"
        # Masked number check
        assert "+1" in telecom_ev.normalized_fields["masked_phone"]
        assert "650" not in telecom_ev.normalized_fields["masked_phone"]

        # Item 2: Public search mention
        search_ev = out.evidence_items[1]
        assert search_ev.source_type == "public_web_mention"
        assert "example.com" in search_ev.source_url
        assert search_ev.confidence == "low"


@pytest.mark.asyncio
async def test_phoneinfoga_timeout_handling() -> None:
    adapter = PhoneInfogaAdapter()

    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(side_effect=TimeoutError())
    mock_proc.kill = AsyncMock()
    mock_proc.wait = AsyncMock()

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        patch("app.tools.adapters.phoneinfoga_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "timeout"
        assert "PHONEINFOGA_TIMEOUT" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_rate_limiting_detected() -> None:
    adapter = PhoneInfogaAdapter()

    mock_proc = AsyncMock()
    mock_proc.returncode = 1
    mock_proc.communicate = AsyncMock(
        return_value=(b"", b"Error 429 Too Many Requests: Rate limit exceeded")
    )

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        patch("app.tools.adapters.phoneinfoga_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "rate_limited"
        assert "PHONEINFOGA_RATE_LIMITED" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_execution_failure() -> None:
    adapter = PhoneInfogaAdapter()

    mock_proc = AsyncMock()
    mock_proc.returncode = 1
    mock_proc.communicate = AsyncMock(
        return_value=(b"", b"Fatal error: failed to resolve host")
    )

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        patch("app.tools.adapters.phoneinfoga_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "error"
        assert "PHONEINFOGA_EXECUTION_FAILED" in (out.error_message or "")


@pytest.mark.asyncio
async def test_phoneinfoga_cache_hit() -> None:
    adapter = PhoneInfogaAdapter()
    fake_cached = {
        "status": "success",
        "evidence_items": [
            {
                "source_url": "phoneinfoga://numbering/+16502530000",
                "source_domain": "phoneinfoga",
                "source_type": "phone_metadata",
                "title": "Cached Phone Intelligence",
                "snippet_or_excerpt": "Cached snippet",
                "confidence": "low",
                "limitations": [],
                "normalized_fields": {"e164": "+16502530000"},
            }
        ],
    }

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch(
            "app.tools.adapters.phoneinfoga_adapter.get_osint_cached_response",
            return_value=fake_cached,
        ),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "success"
        assert out.cached is True
        assert len(out.evidence_items) == 1
        assert out.evidence_items[0].title == "Cached Phone Intelligence"


@pytest.mark.asyncio
async def test_phoneinfoga_plain_text_fallback_parsing() -> None:
    adapter = PhoneInfogaAdapter()

    plain_text = (
        "---- PhoneInfoga Scan ----\n"
        "Country: United Kingdom\n"
        "Carrier: Vodafone UK\n"
        "Line type: Mobile\n"
        "Found result: https://example.co.uk/forum/thread/999\n"
    )

    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(plain_text.encode("utf-8"), b""))

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+447911123456", user_confirmed=True)
        )
        assert out.status == "success"
        assert len(out.evidence_items) >= 2
        meta_ev = out.evidence_items[0]
        assert meta_ev.normalized_fields["country"] == "United Kingdom"
        assert meta_ev.normalized_fields["carrier"] == "Vodafone UK"


# ============================================================================
# 5. EVIDENCE INGESTION & DEDUPLICATION
# ============================================================================


@pytest.mark.asyncio
async def test_phoneinfoga_evidence_ingestion_and_dedup(db_session: Session) -> None:
    case = Case(title="Phone Test Case", purpose="PhoneInfoga Ingest", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    tool_run = ToolRun(
        case_id=case.id,
        tool_name="phoneinfoga",
        tool_version="2.11.0",
        status="running",
    )
    db_session.add(tool_run)
    db_session.commit()
    db_session.refresh(tool_run)

    adapter = PhoneInfogaAdapter()
    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(MOCK_PHONEINFOGA_JSON.encode("utf-8"), b""))

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )

    # Ingest evidence
    records = ingest_tool_output_to_evidence(db_session, case.id, tool_run, out)
    assert len(records) > 0
    for r in records:
        assert r.confidence == "low"
        assert r.verification_status == "unverified"

    # Ingest duplicate output — should not duplicate records
    records_dup = ingest_tool_output_to_evidence(db_session, case.id, tool_run, out)
    assert len(records_dup) == 0


# ============================================================================
# 6. AGENT DISCOVERY & CALL VALIDATION
# ============================================================================


def test_agent_tool_call_validation() -> None:
    assert validate_gemini_tool_call("phoneinfoga") is True
    assert validate_gemini_tool_call("unregistered_random_tool") is False

    declarations = get_enabled_tool_declarations()
    names = [d["name"] for d in declarations]
    assert "phoneinfoga" in names


# ============================================================================
# 7. BRANCHING ENGINE COMPATIBILITY
# ============================================================================


@pytest.mark.asyncio
async def test_phoneinfoga_branch_validation_and_execution(db_session: Session) -> None:
    case = Case(title="Branch Case", purpose="Testing PhoneInfoga Branch", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # Initial target input
    t_inp = TargetInput(
        case_id=case.id,
        type="phone",
        original_value="+16502530000",
        normalized_value="+16502530000",
        sha256="hash123",
    )
    db_session.add(t_inp)

    # Trigger evidence containing the phone number
    ev = Evidence(
        case_id=case.id,
        source_domain="phone_provider",
        source_type="phone_metadata",
        raw_value="+16502530000",
        normalized_value="+16502530000",
        content_hash="phone_ev_hash",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()
    db_session.refresh(ev)

    # 1. Validate branch proposal
    prop = BranchProposal(
        action="phoneinfoga",
        input_value="+16502530000",
        input_type="phone",
        trigger_evidence_ids=[ev.id],
        reason="Observed phone number in evidence, scanning telecom allocations and search mentions",
        objective="Phone intelligence scan",
        expected_value="medium",
        risk="medium",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop)
    assert is_valid is True
    assert reason is None

    # 2. Persist branch record
    branch = InvestigationBranch(
        branch_id="branch_phoneinfoga_test",
        case_id=case.id,
        trigger_evidence_ids=json.dumps([ev.id]),
        entity_value="+16502530000",
        entity_type="phone",
        action="phoneinfoga",
        objective="Phone scan",
        reason="Valid ground lead",
        status="validated",
    )
    db_session.add(branch)
    db_session.commit()

    # 3. Execute branch
    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(MOCK_PHONEINFOGA_JSON.encode("utf-8"), b""))

    with (
        patch.object(settings, "ENABLE_PHONEINFOGA", True),
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", return_value=mock_proc),
    ):
        result = await execute_investigation_branch(
            db_session, branch.branch_id, user_confirmed=True
        )
        assert result["status"] == "completed"
        assert result["evidence_created"] > 0
        assert branch.status == "completed"
