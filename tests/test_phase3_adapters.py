import os
import tempfile
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image
from sqlalchemy.orm import Session

from app.models import Case, Evidence, Relationship, TargetInput
from app.tools.adapters.exiftool_adapter import ExifToolAdapter
from app.tools.adapters.face_quality_adapter import FaceQualityAdapter
from app.tools.adapters.imagehash_adapter import ImageHashAdapter
from app.tools.adapters.libphonenumber_adapter import LibphonenumberAdapter
from app.tools.adapters.networkx_graph_adapter import NetworkXGraphAdapter
from app.tools.adapters.tesseract_adapter import TesseractAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.fixture
def temp_test_image() -> Generator[str, None, None]:
    """Creates a temporary valid PNG image for testing."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        img = Image.new("RGB", (200, 200), color=(73, 109, 137))
        img.save(tmp.name)
        tmp_path = tmp.name
    yield tmp_path
    if os.path.exists(tmp_path):
        try:
            os.remove(tmp_path)
        except OSError:
            pass


# ============================================================================
# 1. LIBPHONENUMBER ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_libphonenumber_valid_us_number() -> None:
    adapter = LibphonenumberAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="phone", value="+1 650 253 0000"))

    assert out.status == "success"
    assert len(out.evidence_items) == 1
    ev = out.evidence_items[0]
    assert ev.normalized_fields["e164"] == "+16502530000"
    assert ev.normalized_fields["region_iso"] == "US"
    assert ev.normalized_fields["is_valid"] is True
    assert "Strictly does not prove subscriber name" in ev.limitations[0]


@pytest.mark.asyncio
async def test_libphonenumber_invalid_number() -> None:
    adapter = LibphonenumberAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="phone", value="12"))
    assert out.status == "error"
    assert "too short or invalid" in (out.error_message or "").lower()


# ============================================================================
# 2. EXIFTOOL / PIL METADATA ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_exiftool_adapter_success(temp_test_image: str) -> None:
    adapter = ExifToolAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="image_ref", value=temp_test_image))

    assert out.status == "success"
    assert len(out.evidence_items) == 1
    ev = out.evidence_items[0]
    assert ev.normalized_fields["width"] == 200
    assert ev.normalized_fields["height"] == 200
    assert ev.normalized_fields["format"] == "PNG"


@pytest.mark.asyncio
async def test_exiftool_adapter_missing_file() -> None:
    adapter = ExifToolAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="image_ref", value="/tmp/non_existent_img_123.jpg")
    )
    assert out.status == "error"
    assert "not found" in (out.error_message or "").lower()


# ============================================================================
# 3. IMAGE HASH ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_imagehash_adapter(temp_test_image: str) -> None:
    adapter = ImageHashAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="image_ref", value=temp_test_image))

    assert out.status == "success"
    assert len(out.evidence_items) == 1
    ev = out.evidence_items[0]
    assert len(ev.normalized_fields["sha256"]) == 64
    assert "dhash" in ev.normalized_fields
    assert "ahash" in ev.normalized_fields


# ============================================================================
# 4. TESSERACT OCR ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_tesseract_missing_binary(temp_test_image: str) -> None:
    adapter = TesseractAdapter()
    with patch("shutil.which", return_value=None):
        out = await adapter.execute(OSINTToolInput(input_type="image_ref", value=temp_test_image))
        assert out.status == "not_configured"
        assert "Tesseract binary not installed" in (out.error_message or "")


@pytest.mark.asyncio
async def test_tesseract_mock_execution(temp_test_image: str) -> None:
    adapter = TesseractAdapter()
    mock_text = b"URGENT: Verify your account immediately\nWire funds to Bank of Testing\n"

    with (
        patch("shutil.which", return_value="/usr/local/bin/tesseract"),
        patch("asyncio.create_subprocess_exec") as mock_exec,
    ):
        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (mock_text, b"")
        mock_exec.return_value = mock_proc

        out = await adapter.execute(OSINTToolInput(input_type="image_ref", value=temp_test_image))
        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert "URGENT" in ev.normalized_fields["text"]
        assert ev.normalized_fields["line_count"] == 2
        assert "algorithmic text reconstruction" in ev.limitations[0]


# ============================================================================
# 5. FACE QUALITY ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_face_quality_adapter(temp_test_image: str) -> None:
    adapter = FaceQualityAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="image_ref", value=temp_test_image))

    assert out.status == "success"
    assert len(out.evidence_items) == 1
    ev = out.evidence_items[0]
    assert "sharpness_score" in ev.normalized_fields
    assert "mean_brightness" in ev.normalized_fields
    assert "framing_type" in ev.normalized_fields
    assert ev.normalized_fields["biometrics_extracted"] is False
    assert "strictly NOT facial recognition" in ev.limitations[0]


# ============================================================================
# 6. NETWORKX GRAPH ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_networkx_graph_adapter(db_session: Session) -> None:
    # 1. Create case
    case = Case(
        title="Graph Test Case",
        purpose="Testing Link Graph",
        authorization_acknowledged=True,
        status="active",
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # 2. Add clues
    clue = TargetInput(
        case_id=case.id,
        type="username",
        original_value="fraudster_99",
        normalized_value="fraudster_99",
        sha256="hash1",
    )
    db_session.add(clue)

    # 3. Add evidence
    ev1 = Evidence(
        case_id=case.id,
        source_type="search_result",
        title="Social Mention",
        snippet_or_excerpt="Found account fraudster_99",
        content_hash="c_hash_1",
        status="unverified_lead",
        confidence="low",
        verification_status="unverified",
    )
    ev2 = Evidence(
        case_id=case.id,
        source_type="phone_metadata",
        title="Phone Meta",
        snippet_or_excerpt="E.164: +12025550199",
        content_hash="c_hash_2",
        status="public_fact",
        confidence="medium",
        verification_status="verified",
    )
    db_session.add_all([ev1, ev2])
    db_session.commit()
    db_session.refresh(ev1)
    db_session.refresh(ev2)

    # 4. Add relationship
    rel = Relationship(
        case_id=case.id,
        from_evidence_id=ev1.id,
        to_evidence_id=ev2.id,
        relationship_type="correlated_clue",
        reason="Username profile matches contact info",
        confidence="medium",
        human_verified=True,
    )
    db_session.add(rel)
    db_session.commit()

    # 5. Execute NetworkX Adapter
    with patch("app.tools.adapters.networkx_graph_adapter.SessionLocal", return_value=db_session):
        adapter = NetworkXGraphAdapter()
        out = await adapter.execute(OSINTToolInput(input_type="case_id", value=str(case.id)))

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert ev.normalized_fields["node_count"] == 3  # 1 clue + 2 evidence
        assert ev.normalized_fields["edge_count"] == 1  # 1 relationship edge
        assert "Nodes" in ev.title


@pytest.mark.asyncio
async def test_networkx_graph_invalid_case(db_session: Session) -> None:
    with patch("app.tools.adapters.networkx_graph_adapter.SessionLocal", return_value=db_session):
        adapter = NetworkXGraphAdapter()
        out = await adapter.execute(OSINTToolInput(input_type="case_id", value="999999"))
        assert out.status == "error"
        assert "not found" in (out.error_message or "").lower()
