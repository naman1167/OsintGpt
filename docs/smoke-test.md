# FraudTrace OSINT Agent — Local Smoke Test Guide

This document describes how to perform a complete local smoke test of the FraudTrace OSINT Agent using only synthetic non-identifying data.

---

## 1. Automated Smoke Test Command
```bash
pytest tests/unit/test_end_to_end_flow.py -v
```

---

## 2. Manual Step-by-Step UI Smoke Test

### Step 1: Health & Provider Check
1. Open `http://127.0.0.1:8000/api/health` in your browser. Verify `{"status": "ok"}`.
2. Open `http://127.0.0.1:8000/api/providers`. Verify that `active_provider` is `manual` or `mock`, and all cloud tools are disabled by default.

### Step 2: Consent & Case Creation
1. Navigate to `http://127.0.0.1:8000/welcome`.
2. Accept the defensive lawful use acknowledgement.
3. Click **"New Investigation Case"** on the dashboard.
4. Fill in:
   - **Title**: `Smoke Test Investigation 2026`
   - **Purpose**: `Victim Assistance`
   - Check the lawful authorization checkbox.
5. Click **"Create Case"**.

### Step 3: Add Synthetic Target Inputs
Add the following synthetic test inputs:
- **Username**: `fraudtrace_demo_user_2026`
- **Domain**: `example.invalid`
- **Phone**: `+1 202-555-0100`

### Step 4: Execute Local / Mock Tools
1. Under domain clue `example.invalid`, click **⚡ Heuristics**. Verify local URL analysis completes without external network traffic.
2. Under phone clue `+1 202-555-0100`, click **⚡ Local Meta**. Verify E.164 parsing and numbering plan metadata load.

### Step 5: Verify Evidence Provenance & Human Review
1. Inspect the Evidence table. Notice evidence items have an initial status of `unverified_lead` and confidence bounded by policy.
2. Click **Verify Finding**. Provide an analyst note and confirm the status transitions to `verified`.

### Step 6: Export Investigation Report
1. Click **Export Report** → **Markdown Report**.
2. Verify all mandatory disclaimers, evidence IDs (`EVID-...`), and limitations are rendered.

### Step 7: Cleanup / Deletion
1. Click **Delete Case** and confirm.
2. Verify the case and all associated evidence records are purged from the database.
