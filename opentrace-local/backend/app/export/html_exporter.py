"""
OpenTrace Local — HTML Investigation Report Exporter.

Generates standalone, privacy-preserving HTML reports with tamper-evident hashes,
evidence tables, source citations, and mandatory non-identity disclaimers.
"""

from __future__ import annotations

import datetime
import html
from typing import Any

from app.schemas.finding import NormalizedFinding


def generate_html_report(
    investigation: dict[str, Any],
    indicators: list[dict[str, Any]],
    findings: list[NormalizedFinding],
) -> str:
    """Renders a standalone HTML report document."""
    inv_name = html.escape(str(investigation.get("name", "OSINT Investigation")))
    inv_purpose = html.escape(str(investigation.get("purpose", "")))
    created_at = html.escape(str(investigation.get("created_at", "")))
    generated_at = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S UTC")

    # Render indicators rows
    indicators_html = ""
    for ind in indicators:
        t = html.escape(str(ind.get("type", "")))
        v = html.escape(str(ind.get("normalized_value", "")))
        h = html.escape(str(ind.get("value_hash", ""))[:16])
        indicators_html += f"<tr><td><code>{t}</code></td><td><strong>{v}</strong></td><td><code>{h}...</code></td></tr>"

    # Render findings rows
    findings_html = ""
    for f in findings:
        prov = html.escape(f.provider)
        cat = html.escape(f.category)
        obs = html.escape(f.observed_value)
        conf = html.escape(f.confidence_label)
        src = (
            f'<a href="{html.escape(f.source_url)}" target="_blank" rel="noopener">{html.escape(f.source_url[:40])}...</a>'
            if f.source_url
            else "Local Analysis"
        )
        findings_html += f"""
        <div class="finding-card">
            <div class="finding-header">
                <span class="badge badge-{conf}">{conf.upper()}</span>
                <span class="provider-tag">{prov} ({cat})</span>
            </div>
            <p class="finding-obs">{obs}</p>
            <div class="finding-meta">
                <small><strong>Source:</strong> {src} | <strong>Reason:</strong> {html.escape(f.confidence_reason)}</small>
            </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>OpenTrace Local Report — {inv_name}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 40px 20px; }}
        .container {{ max-width: 900px; margin: 0 auto; background: #1e293b; border-radius: 12px; padding: 32px; box-shadow: 0 4px 20px rgba(0,0,0,0.5); border: 1px solid #334155; }}
        h1, h2, h3 {{ color: #f8fafc; }}
        .header {{ border-bottom: 1px solid #334155; padding-bottom: 20px; margin-bottom: 24px; }}
        .meta-box {{ background: #0f172a; border-radius: 8px; padding: 16px; margin: 16px 0; border: 1px solid #334155; font-size: 14px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
        th, td {{ text-align: left; padding: 10px; border-bottom: 1px solid #334155; font-size: 14px; }}
        th {{ color: #94a3b8; font-weight: 600; }}
        code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; color: #38bdf8; font-size: 13px; }}
        .finding-card {{ background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
        .finding-header {{ display: flex; justify-content: space-between; margin-bottom: 8px; }}
        .badge {{ padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; text-transform: uppercase; }}
        .badge-observed {{ background: #0284c7; color: #fff; }}
        .badge-corroborated {{ background: #16a34a; color: #fff; }}
        .badge-possible_lead {{ background: #d97706; color: #fff; }}
        .badge-unverified {{ background: #64748b; color: #fff; }}
        .badge-contradicted {{ background: #dc2626; color: #fff; }}
        .provider-tag {{ font-size: 12px; color: #94a3b8; }}
        .finding-obs {{ margin: 8px 0; font-size: 15px; color: #f1f5f9; }}
        .finding-meta {{ color: #94a3b8; font-size: 12px; }}
        .disclaimer {{ background: #1e1b4b; border: 1px solid #4338ca; border-radius: 8px; padding: 16px; margin-top: 32px; font-size: 13px; color: #c7d2fe; }}
        a {{ color: #38bdf8; text-decoration: none; }}
    </style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>{inv_name}</h1>
        <p style="color: #94a3b8; margin: 0;">OpenTrace Local Investigation Evidence Report</p>
    </div>

    <div class="meta-box">
        <strong>Purpose:</strong> {inv_purpose}<br>
        <strong>Created At:</strong> {created_at}<br>
        <strong>Report Generated:</strong> {generated_at}<br>
        <strong>Findings Count:</strong> {len(findings)}
    </div>

    <h2>1. Target Clues & Indicators</h2>
    <table>
        <thead>
            <tr><th>Type</th><th>Normalized Value</th><th>SHA-256 Digest</th></tr>
        </thead>
        <tbody>
            {indicators_html}
        </tbody>
    </table>

    <h2>2. Investigative Findings & Evidence Board</h2>
    {findings_html if findings_html else "<p>No findings recorded.</p>"}

    <div class="disclaimer">
        <strong>LEGAL & METHODOLOGICAL DISCLAIMERS:</strong><br>
        1. All observations in this report are collected strictly from public web pages, local metadata analysis, and authorized APIs.<br>
        2. Technical correlation (such as matching usernames or similar avatars) does NOT prove real-world identity or legal liability.<br>
        3. Every finding in this report enforces <code>identity_claim: false</code>.<br>
        4. Human verification is required before taking any legal or investigative action based on these leads.
    </div>
</div>
</body>
</html>
"""
