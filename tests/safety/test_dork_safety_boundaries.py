"""
Safety boundary tests — verifies strict blocking of passwords, exploits, and private data in dork engine.
"""

import pytest

from app.dorks.dork_catalogue import get_blocked_dork_templates, get_safe_dork_templates
from app.dorks.dork_classifier import classify_dork_template
from app.dorks.dork_safety import check_sensitive_keywords
from app.tools.adapters.safe_dork_search_adapter import SafeDorkSearchAdapter
from app.tools.osint_base import OSINTToolInput


class TestDorkSafetyBoundaries:
    def test_no_blocked_dork_in_safe_catalogue(self) -> None:
        """Safe catalogue must NEVER contain sensitive, exploit, or blocked templates."""
        safe_list = get_safe_dork_templates()
        for dork in safe_list:
            assert dork.safety_status == "safe"
            assert dork.enabled is True
            # Zero blocked keywords in safe templates
            violations = check_sensitive_keywords(dork.template)
            assert len(violations) == 0, f"Violation in safe template: {dork.template}"

    def test_blocked_templates_have_non_safe_status(self) -> None:
        """Blocked templates in catalogue must be disabled and explicitly categorized."""
        blocked_list = get_blocked_dork_templates()
        for dork in blocked_list:
            assert dork.enabled is False
            assert dork.safety_status in (
                "blocked_sensitive",
                "blocked_exploitative",
                "blocked_private_targeting",
                "catalogue_only",
                "manual_review_required",
            )

    @pytest.mark.parametrize(
        "exploit_query",
        [
            'site:target.com inurl:admin "password"',
            "site:target.com filetype:sql dump",
            "site:target.com inurl:id=1 union select",
            "site:target.com inurl:wp-admin",
            "site:target.com inurl:phpmyadmin",
            "site:target.com dox national_id",
            "site:target.com .env token",
            "site:target.com id_rsa private_key",
        ],
    )
    def test_exploit_and_credential_queries_strictly_classified_as_blocked(
        self, exploit_query: str
    ) -> None:
        res = classify_dork_template(exploit_query)
        assert res.safe_to_execute is False
        assert res.safety_status != "safe"

    @pytest.mark.asyncio
    async def test_safe_dork_adapter_refuses_sensitive_raw_input(self) -> None:
        adapter = SafeDorkSearchAdapter()
        inp = OSINTToolInput(
            input_type="username",
            value="admin password dump",
            user_confirmed=True,
            authorization_scope="authorized_incident_response",
        )
        out = await adapter.execute(inp)
        assert out.status == "blocked"
        assert len(out.evidence_items) == 0
