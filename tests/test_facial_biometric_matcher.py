import io
import pytest
from PIL import Image
from app.core.facial_biometric_matcher import (
    _compute_local_histogram_similarity,
    _normalize_and_crop_face,
    compare_facial_biometrics,
)


def _create_dummy_image_bytes(color: tuple[int, int, int] = (180, 140, 100)) -> bytes:
    img = Image.new("RGB", (200, 200), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_histogram_similarity_identical():
    img_bytes = _create_dummy_image_bytes((120, 80, 50))
    sim = _compute_local_histogram_similarity(img_bytes, img_bytes)
    assert sim >= 0.85


def test_normalize_and_crop():
    img_bytes = _create_dummy_image_bytes((150, 100, 70))
    norm_bytes, meta = _normalize_and_crop_face(img_bytes)
    assert len(norm_bytes) > 0
    assert meta["width"] == 200
    assert meta["height"] == 200


@pytest.mark.asyncio
async def test_compare_facial_biometrics_dummy_images():
    img1 = _create_dummy_image_bytes((120, 90, 60))
    img2 = _create_dummy_image_bytes((125, 95, 65))

    res = await compare_facial_biometrics(
        reference_image=img1,
        candidate_image=img2,
        candidate_label="Twitter @namansethi_",
        target_username="namansethiiii",
    )

    assert res["status"] == "success"
    assert "match_confidence" in res
    assert 0 <= res["match_confidence"] <= 100
    assert "classification" in res
    assert "reference_thumbnail" in res
    assert res["reference_thumbnail"].startswith("data:image/jpeg;base64,")
    assert "candidate_thumbnail" in res
    assert "markdown" in res
    assert "Facial Biometric Verification Dossier" in res["markdown"]
