# Gemini 3.5 Orchestration & End-to-End Investigation Architecture

## Overview
FraudTrace integrates Gemini 3.5 orchestration with strict tool registry controls, automatic evidence ingestion, claim ledger assertions, explainable confidence scoring, and human review approval gates.

```
+------------------+      +-------------------+      +----------------------+
| User Objective   | ---> | Gemini Function   | ---> | Plan Proposal        |
| & Case Inputs    |      | Calling Contract  |      | (awaiting_approval)  |
+------------------+      +-------------------+      +----------------------+
                                                               |
                                                               v
+------------------+      +-------------------+      +----------------------+
| Automatic        | <--- | Executable OSINT  | <--- | Human Plan           |
| Evidence Ingest  |      | Tool Adapter      |      | Approval & Budget    |
+------------------+      +-------------------+      +----------------------+
         |
         v
+------------------+      +-------------------+      +----------------------+
| Claim Ledger &   | ---> | Human Review      | ---> | Structured JSON &    |
| Graph Validation |      | Verification Gate |      | Markdown Report      |
+------------------+      +-------------------+      +----------------------+
```

## Key Components & Workflow Steps
1. **Plan Proposal (`orchestrator.py`)**:
   - Analyzes target inputs (usernames, domains, phone numbers, emails, crypto addresses).
   - Generates plan steps using registered & enabled adapters ONLY.
   - Status set to `awaiting_approval`.
2. **Plan Approval & Execution (`execute_approved_plan`)**:
   - Enforces `MAX_QUERIES_PER_RUN` budget cap.
   - Checks cancel token before executing each step.
   - Validates tools via `validate_gemini_tool_call`.
3. **Automatic Evidence Ingestion (`evidence_ingest.py`)**:
   - Converts structured adapter outputs into database `Evidence` records.
   - Applies sensitive data redaction.
   - Computes `content_hash` for automatic deduplication.
   - Assigns first-pass confidence bounds via `confidence_engine.py`.
4. **Claim Ledger & Correlation Graph (`claim_ledger.py`, `correlation_graph.py`)**:
   - Maps report assertions to evidence IDs. Fact claims without evidence are reclassified to `analysis`.
   - Validates relationships against forbidden identity types (`same_person`, `confirmed_identity`).
5. **Human Review Gate (`evidence_lifecycle.py`)**:
   - Enforces human-analyst-only approval for evidence (`actor_type="human"`).
6. **Report Export (`exporter.py`)**:
   - Exports 15-section structured JSON and Markdown reports containing evidence IDs and mandatory disclaimers.
