"""
Unit tests for Dork Knowledge Base data models and provenance.
"""

from app.dorks.models import (
    DorkExecutionOutput,
    DorkSource,
    DorkTemplate,
    QueryExecution,
)
from app.dorks.provenance import (
    build_provenance_attribution,
    compute_sha256,
    generate_dork_id,
    generate_source_id,
)


def test_dork_source_creation_and_provenance() -> None:
    src_url = "https://github.com/cipher387/Dorks-collections-list"
    src_id = generate_source_id(src_url, "c387d01")
    c_hash = compute_sha256("test content")

    source = DorkSource(
        source_id=src_id,
        source_url=src_url,
        source_type="github_repo",
        title="Dorks Collections List",
        revision_or_commit="c387d01",
        content_hash=c_hash,
        review_status="verified",
    )
    assert source.source_id.startswith("SRC-")
    assert source.source_type == "github_repo"
    assert source.content_hash == c_hash

    attrib = build_provenance_attribution(
        source_url=src_url,
        revision=source.revision_or_commit,
        retrieved_at=source.retrieved_at,
        content_hash=c_hash,
    )
    assert src_url in attrib
    assert c_hash[:12] in attrib


def test_dork_template_defaults_and_id_generation() -> None:
    template_str = 'site:instagram.com "{username}"'
    dork_id = generate_dork_id(template_str, "google")

    dork = DorkTemplate(
        dork_id=dork_id,
        template=template_str,
        placeholders=["{username}"],
        category="username_search",
        safety_status="safe",
        risk_level="low",
    )
    assert dork.dork_id.startswith("DORK-")
    assert dork.category == "username_search"
    assert dork.enabled is True
    assert "{username}" in dork.placeholders


def test_query_execution_and_output_model() -> None:
    q_exec = QueryExecution(
        dork_id="DORK-12345678",
        rendered_query='site:instagram.com "target_user"',
        target_type="username",
        masked_target_hash="abc123hash",
        search_provider="mock",
        status="success",
        result_count=2,
    )
    assert q_exec.status == "success"
    assert q_exec.result_count == 2

    out = DorkExecutionOutput(
        query=q_exec.rendered_query,
        dork_id=q_exec.dork_id,
        status="success",
        provider_name="mock",
        results=[{"url": "https://instagram.com/target_user", "title": "Instagram"}],
        evidence_count=1,
    )
    assert out.evidence_count == 1
    assert "public indexed reference" in out.disclaimer
