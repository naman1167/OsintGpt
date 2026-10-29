"""
OpenTrace Local — Local Tools Unit Tests (ExifTool, Sherlock, Maigret).
100% mocked subprocess calls.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.exiftool import ExifToolAdapter
from app.local_tools.maigret import MaigretAdapter
from app.local_tools.sherlock import SherlockAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_exiftool_adapter_success() -> None:
    adapter = ExifToolAdapter()

    fake_exif_json = json.dumps(
        [
            {
                "FileType": "JPEG",
                "FileSize": "1.2 MB",
                "CreateDate": "2026:08:14 12:00:00",
                "Make": "Apple",
                "Model": "iPhone 15",
                "Software": "iOS 18.0",
                "GPSLatitude": "37.7749 N",
                "GPSLongitude": "122.4194 W",
            }
        ]
    )

    mock_res = SubprocessResult(
        command="exiftool",
        args=["-j", "-q", "/fake/path.jpg"],
        exit_code=0,
        stdout=fake_exif_json,
        stderr="",
        duration_seconds=0.2,
    )

    with (
        patch("os.path.isfile", return_value=True),
        patch("app.local_tools.exiftool.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "image_file", "/fake/path.jpg")

        assert len(findings) == 1
        f = findings[0]
        assert f.provider == "exiftool"
        assert f.confidence_label == "observed"
        assert f.identity_claim is False
        assert "Apple iPhone 15" in f.observed_value
        assert f.data["gps_latitude"] == "37.7749 N"
        assert len(f.evidence) == 2


@pytest.mark.asyncio
async def test_sherlock_adapter_mocked_results() -> None:
    adapter = SherlockAdapter()

    mock_stdout = """
[*] Checking username target_scammer on:
[+] Instagram: https://www.instagram.com/target_scammer
[+] GitHub: https://www.github.com/target_scammer
[*] Search completed with 2 results
"""
    mock_res = SubprocessResult(
        command="sherlock",
        args=["target_scammer", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout=mock_stdout,
        stderr="",
        duration_seconds=1.5,
    )

    with patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)), \
         patch.object(adapter, "get_version", return_value="0.13.0"):
        findings = await adapter.run("inv_1", "ind_1", "username", "target_scammer")

        assert len(findings) == 2
        for f in findings:
            assert f.provider == "sherlock"
            assert f.confidence_label == "possible_lead"
            assert f.identity_claim is False
            assert f.data["username"] == "target_scammer"
            assert f.source_url.startswith("https://")


@pytest.mark.asyncio
async def test_maigret_adapter_mocked_results() -> None:
    adapter = MaigretAdapter()

    mock_stdout = """
[+] Twitter: https://twitter.com/target_scammer
[+] Reddit: https://www.reddit.com/user/target_scammer
"""
    mock_res = SubprocessResult(
        command="maigret",
        args=["target_scammer", "--top-sites", "50", "--timeout", "5", "--print-found"],
        exit_code=0,
        stdout=mock_stdout,
        stderr="",
        duration_seconds=2.1,
    )

    with patch("app.local_tools.maigret.run_safe_subprocess", AsyncMock(return_value=mock_res)):
        findings = await adapter.run("inv_1", "ind_1", "username", "target_scammer")

        assert len(findings) == 2
        for f in findings:
            assert f.provider == "maigret"
            assert f.confidence_label == "possible_lead"
            assert f.identity_claim is False
            assert f.source_url.startswith("https://")
