"""
Unit tests for deterministic Dork Classifier.
"""

from app.dorks.dork_classifier import classify_dork_template


def test_classifier_identifies_safe_username_dork() -> None:
    res = classify_dork_template('site:instagram.com "{username}"', "Instagram username lookup")
    assert res.category == "username_search"
    assert res.safety_status == "safe"
    assert res.risk_level == "low"
    assert res.safe_to_execute is True


def test_classifier_identifies_safe_domain_document_dork() -> None:
    res = classify_dork_template("site:{domain} filetype:pdf", "Public PDF search")
    assert res.category == "document_search"
    assert res.safety_status == "safe"
    assert res.risk_level == "low"
    assert res.safe_to_execute is True


def test_classifier_blocks_sensitive_credential_dorks() -> None:
    res = classify_dork_template("site:{domain} inurl:password", "Password page search")
    assert res.category == "sensitive_data"
    assert res.safety_status == "blocked_sensitive"
    assert res.risk_level == "high"
    assert res.safe_to_execute is False
    assert len(res.blocked_keywords) >= 1


def test_classifier_blocks_exploit_and_admin_dorks() -> None:
    res = classify_dork_template("site:{domain} inurl:wp-admin", "WordPress admin panel discovery")
    assert res.category == "exploit_testing"
    assert res.safety_status == "blocked_exploitative"
    assert res.risk_level == "high"
    assert res.safe_to_execute is False


def test_classifier_blocks_private_person_doxxing() -> None:
    res = classify_dork_template('"{username}" doxbin national_id', "Doxxing search")
    assert res.category == "person_targeting"
    assert res.safety_status == "blocked_private_targeting"
    assert res.risk_level == "high"
    assert res.safe_to_execute is False
