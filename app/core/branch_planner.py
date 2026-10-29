"""
LLM Branch Planner Engine.

Builds evidence-grounded dynamic prompts using RAG playbooks,
requests structured JSON branch proposals, and parses candidate proposals.

RULES:
- LLM proposes candidate branches.
- Every branch MUST reference trigger_evidence_ids.
- NEVER invent entities or credentials.
- NEVER claim identical accounts belong to the same person.
"""

import json
import logging
from typing import Any

from app.models import Evidence
from app.schemas import BranchProposal

logger = logging.getLogger(__name__)

BRANCH_PLANNER_SYSTEM_INSTRUCTION = """
You are the Autonomous Investigation Branch Planner for FraudTrace OSINT Agent.
Your job is to analyze new evidence and propose high-value, evidence-grounded candidate investigation branches.

STRICT BOUNDARIES & SAFETY RULES:
1. You DO NOT execute tools. You ONLY propose candidate branches.
2. Every proposed branch MUST reference one or more trigger evidence IDs (e.g. trigger_evidence_ids: [12]).
3. NEVER invent or hallucinate entities, usernames, URLs, domains, phones, or emails that are not directly observed in the evidence.
4. NEVER assume or claim that two accounts belong to the same real-world person.
5. NEVER propose searching passwords, session cookies, OTPs, or private credentials.
6. Prefer a small number (1 to 3) of high-value, grounded branches over speculative exploration.
7. Return ONLY valid JSON with key "branches", containing an array of branch proposal objects.

ATTACK SURFACE CHAINING HEURISTICS:
- Apply multi-hop pivot principles across discovered technical nodes:
  * Bio Links / Aggregators (Linktree, Beacons) -> Propose URL/domain analysis on target links.
  * Avatars / Media -> Propose reverse image search or image hashing.
  * GitHub profiles -> Propose checking commit author emails and SSH/GPG keys.
  * Discord / Twitter -> Check for linked third-party accounts (Spotify, Steam, GitHub, Reddit) and Snowflake IDs.
  * Reddit / Forums -> Check comment histories and moderation records for geographic anchors.

RESPONSE SCHEMA:
{
  "branches": [
    {
      "action": "tool_name",
      "input_value": "observed_entity_string",
      "input_type": "domain|username|phone|email|url|image|crypto_address",
      "trigger_evidence_ids": [12],
      "reason": "Clear justification grounded in evidence #12",
      "objective": "Specific investigative objective",
      "expected_discoveries": ["Discovery A", "Discovery B"],
      "risk": "low|medium|high",
      "expected_value": "low|medium|high",
      "stop_condition": "When to pause or stop this branch"
    }
  ]
}
"""


def build_branch_planner_prompt(
    case_id: int,
    recent_evidences: list[Evidence],
    enabled_tools: list[dict[str, Any]],
    methodology_playbook: str,
) -> str:
    """Builds prompt context combining evidence, tool capabilities, and playbook methodology."""
    evidence_lines = []
    for ev in recent_evidences[:10]:
        evidence_lines.append(
            f"- Evidence ID #{ev.id} [{ev.source_type}]: Title='{ev.title or 'N/A'}', "
            f"Value='{ev.normalized_value or ev.raw_value or 'N/A'}', "
            f"Domain='{ev.source_domain or 'N/A'}', Snippet='{(ev.snippet_or_excerpt or '')[:150]}'"
        )

    tool_lines = []
    for t in enabled_tools:
        tool_lines.append(
            f"- Tool '{t['name']}': Inputs={t.get('supported_inputs', [])}, Description='{t.get('description', '')}'"
        )

    prompt = f"""
### Current Investigation Evidence (Case #{case_id})
{chr(10).join(evidence_lines) if evidence_lines else "No recent evidence items available."}

### Available Executable OSINT Tools
{chr(10).join(tool_lines)}

### Operational Methodology Playbook
{methodology_playbook[:1500]}

Based on the evidence above, propose up to 3 grounded next investigation branches.
Return JSON ONLY.
"""
    return prompt


def parse_branch_proposals(raw_response: str) -> list[BranchProposal]:
    """Parses LLM JSON response into structured BranchProposal models."""
    try:
        # Strip potential markdown code fences
        clean_text = raw_response.strip()
        if clean_text.startswith("```"):
            clean_text = clean_text.split("\n", 1)[-1]
            if clean_text.endswith("```"):
                clean_text = clean_text.rsplit("```", 1)[0]
        clean_text = clean_text.strip()

        data = json.loads(clean_text)
        raw_branches = data.get("branches", [])
        proposals: list[BranchProposal] = []
        for b in raw_branches:
            try:
                proposal = BranchProposal(
                    action=str(b.get("action", "")),
                    input_value=str(b.get("input_value", "")),
                    input_type=str(b.get("input_type", "")),
                    trigger_evidence_ids=[int(x) for x in b.get("trigger_evidence_ids", [])],
                    reason=str(b.get("reason", "")),
                    objective=str(b.get("objective", "")),
                    expected_discoveries=[str(x) for x in b.get("expected_discoveries", [])],
                    risk=str(b.get("risk", "low")),
                    expected_value=str(b.get("expected_value", "medium")),
                    stop_condition=b.get("stop_condition"),
                )
                proposals.append(proposal)
            except Exception as e:
                logger.warning(f"Skipping invalid branch proposal object: {e}")
        return proposals
    except Exception as e:
        logger.error(f"Failed to parse LLM branch proposals JSON: {e}")
        return []
