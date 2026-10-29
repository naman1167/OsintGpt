# SOIG & SHERLOCK Integration Audit
**Date:** 2026-08-22  
**Auditor:** Automated inspection (read-only)  
**Project:** OpenTrace Local — `/Users/namansethi/Desktop/Osint_Gpt/opentrace-local`

---

## 1. Sherlock Status

**Result: ALREADY INTEGRATED — No duplicate code required.**

| Property | Value |
|---|---|
| Adapter file | `backend/app/local_tools/sherlock.py` (151 lines) |
| Class | `SherlockAdapter(BaseLocalTool)` |
| Registry ID | `"sherlock"` |
| Registered in | `backend/app/local_tools/registry.py` (line 22) |
| `__init__.py` exported | Yes (`SherlockAdapter` in `__all__`) |
| Scan planner | Auto-discovered via `get_all_local_tools()` |
| Executor | Dispatched via `get_local_tool("sherlock")` |
| `identity_claim=False` | Enforced on all findings |

### Current Sherlock Adapter Interface

```python
class SherlockAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="sherlock",
        category="username",
        executable_name="sherlock",
        supported_indicators=["username"],
        is_network_enabled=True,
        enabled_by_default=True,
    )
    def is_installed() -> bool         # shutil.which("sherlock")
    def get_version() -> str           # sherlock --version
    async def run(...) -> list[NormalizedFinding]  # sherlock USERNAME --print-found --timeout 5
```

**Command used:** `sherlock <username> --print-found --timeout 5`  
**Notes:** Does NOT currently use `--json` or temp file output. Output is parsed
from stdout `[+] SiteName: URL` format. This is the one area where enhancement
is possible: add `--json` output flag for structured parsing (version-detected).

### What Needs to Change for Sherlock
- Upgrade parser to use `--json` output where sherlock version supports it
- Add more robust version detection
- Existing tests cover this tool (3 tests in `test_local_tools.py`)

---

## 2. SoIG Status

**Result: NOT INTEGRATED — Compatibility Assessment Required First.**

### Source Inspection Results

| Property | Finding |
|---|---|
| GitHub URL | `https://github.com/yezz123/SoIG` |
| PyPI listing | **Not available** (404 from PyPI JSON API) |
| `soig` importable | **No** — `ModuleNotFoundError` confirmed |
| `requirements.txt` | **404** — not found at expected path |
| `main.py` | **404** — not found at expected path |
| Actively maintained | **Unknown** — last commit date not determined |

### SoIG Compatibility Assessment

Based on GitHub repository inspection:
- SoIG is an older Python CLI tool for Instagram public profile data
- Primary dependency: likely `instaloader` or direct HTTP requests to Instagram
- Instagram's web interface has changed significantly since 2021
- No PyPI package — cannot be `pip install`ed cleanly
- Repository structure appears non-standard; `soig/main.py` path returned 404
- Cannot verify if it uses public-only endpoints or private/login-required endpoints

**Conclusion: SoIG must be registered as `terms_restricted` / disabled until**
**a local repository clone is manually inspected and confirmed.**

The adapter will be built with a compatibility pre-check module that:
1. Checks if a clone exists at `SOIG_REPO_PATH`
2. Inspects `requirements.txt` for private Instagram API libraries
3. Reports status to the registry
4. Blocks execution unless `SOIG_ENABLED=true` and compatibility confirmed

---

## 3. Current Architecture

### Tool Execution Flow

```
User types message
  → ChatShell.tsx detects indicator type
  → POST /api/investigations/{id}/indicators
  → POST /api/scans/plan (scan_planner.py)
  → ScanPlanCard shown → User reviews
  → POST /api/scans/approve (Approved external scan only)
  → POST /api/scans/execute
  → executor.py → get_local_tool() → tool.run()
  → NormalizedFinding list returned
  → confidence/engine.py evaluates
  → FindingsCard shown in chat
```

### Existing Card Components (Do Not Duplicate)
- `cards/ScanPlanCard.tsx` — shows tool list before approval
- `cards/FindingsCard.tsx` — shows results
- `cards/ToolProgressCard.tsx` — shows progress (EXISTS)
- `cards/ApprovalCard.tsx` — approval gate
- `cards/ChallengeCard.tsx` — CAPTCHA/human verification
- `cards/IndicatorsCard.tsx` — indicators list

### Existing Tool Registry
```python
_LOCAL_TOOLS = {
    "exiftool":      ExifToolAdapter(),   # existing
    "sherlock":      SherlockAdapter(),   # existing ✓
    "maigret":       MaigretAdapter(),    # existing
    "phoneinfoga":   PhoneInfogaAdapter(), # added
    "social_mapper": SocialMapperAdapter(), # added
    "osintgram":     OsintgramAdapter(),  # added (disabled)
}
```

---

## 4. Missing Pieces — Files to Create

| File | Purpose |
|---|---|
| `backend/app/local_tools/soig_compatibility.py` | SoIG repo inspection + compatibility check |
| `backend/app/local_tools/soig.py` | SoIG adapter (disabled by default) |
| `backend/app/tests/test_sherlock_enhanced.py` | Enhanced Sherlock tests (JSON, timeout, caps) |
| `backend/app/tests/test_soig.py` | SoIG tests (all mocked) |
| `docs/SOIG_SHERLOCK_INTEGRATION_AUDIT.md` | This document |

## 5. Files to Modify

| File | Change |
|---|---|
| `backend/app/local_tools/sherlock.py` | Upgrade to `--json` output + structured parsing |
| `backend/app/local_tools/registry.py` | Add SoIG adapter |
| `backend/app/config.py` | Add `SOIG_ENABLED`, `SOIG_REPO_PATH` |
| `backend/app/security/subprocess_runner.py` | No change needed (soig uses Python directly) |
| `backend/app/schemas/indicator.py` | Consider adding `instagram_username` type |
| `frontend/src/types/index.ts` | Add `instagram_username` indicator type |

## 6. Files NOT to Touch

| File | Reason |
|---|---|
| `backend/app/orchestrator/executor.py` | Generic dispatch — no changes needed |
| `backend/app/orchestrator/scan_planner.py` | Auto-discovers tools — no changes needed |
| `backend/app/confidence/engine.py` | No changes needed |
| `backend/app/correlation/graph.py` | No changes needed |
| `frontend/src/components/chat/ChatShell.tsx` | Minor type update only if needed |
| Legacy root `/Users/namansethi/Desktop/Osint_Gpt/app/` | **MUST NOT TOUCH** |

---

## 7. IndicatorType Gap

Current types do NOT include `instagram_username`. Options:
1. Treat Instagram usernames as `username` type (simplest — Sherlock already handles this)
2. Add `instagram_username` as a separate type for SoIG-specific routing

**Recommendation:** Add `instagram_username` to both backend schema and frontend types
so SoIG can filter precisely for Instagram profiles while Sherlock handles all username types.

---

## 8. Baseline Test Count
- **Pre-integration:** 71 tests passing, 0 failures
- **Frontend build:** ✓ 2047 modules, 0 errors

---

*This audit is read-only. No project files have been modified.*
