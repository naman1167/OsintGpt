"""
Unit tests for Dork Repository Ingester and Catalogue.
"""

from app.dorks.dork_catalogue import (
    get_blocked_dork_templates,
    get_safe_dork_templates,
)
from app.dorks.link_extractor import extract_markdown_links
from app.dorks.repository_ingester import RepositoryIngester


def test_primary_repository_ingestion_and_provenance() -> None:
    ingester = RepositoryIngester()
    sources = ingester.get_all_sources()
    templates = ingester.get_all_templates()

    assert len(sources) >= 5
    assert len(templates) >= 10

    # Verify primary source exists and has verified status
    primary_src = next((s for s in sources if "cipher387" in s.source_url), None)
    assert primary_src is not None
    assert primary_src.review_status == "verified"
    assert primary_src.content_hash != ""


def test_markdown_link_extraction_with_depth_limits() -> None:
    md_sample = """
    # Resources
    - [DorkingDB](https://github.com/Just-Roma/DorkingDB)
    - [Article on OSINT](https://medium.com/@analyst/osint-guide)
    - [Docs](https://docs.google.com/document/d/123)
    - [Bad Link](javascript:alert(1))
    """
    links = extract_markdown_links(md_sample)
    assert len(links) == 3
    urls = [link.url for link in links]
    assert "https://github.com/Just-Roma/DorkingDB" in urls
    assert "https://medium.com/@analyst/osint-guide" in urls
    assert all(not u.startswith("javascript:") for u in urls)


def test_safe_vs_blocked_template_separation_in_catalogue() -> None:
    safe_templates = get_safe_dork_templates()
    blocked_templates = get_blocked_dork_templates()

    assert len(safe_templates) >= 5
    assert len(blocked_templates) >= 2

    # Safe templates must all be enabled and classified as safe
    for st in safe_templates:
        assert st.enabled is True
        assert st.safety_status == "safe"
        assert st.risk_level in ("low", "medium")

    # Blocked templates must not be executable
    for bt in blocked_templates:
        assert bt.enabled is False
        assert bt.safety_status != "safe"


def test_custom_markdown_ingestion_is_offline_and_safe() -> None:
    ingester = RepositoryIngester()
    custom_md = """
    ## Safe Custom Dorks
    - site:x.com "{username}" - X Search
    - site:reddit.com/user/ "{username}" - Reddit Search
    ## Blocked Dork
    - site:target.com inurl:admin password - Admin password
    """
    source, templates, _links = ingester.ingest_custom_markdown(
        custom_md,
        source_url="https://github.com/custom/repo",
        revision="test1",
    )
    assert source.source_id.startswith("SRC-")
    assert len(templates) == 3
    safe_cnt = sum(1 for t in templates if t.enabled)
    blocked_cnt = sum(1 for t in templates if not t.enabled)
    assert safe_cnt == 2
    assert blocked_cnt == 1
