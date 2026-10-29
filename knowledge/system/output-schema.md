---
id: system/output-schema
title: "Final Report Output Schema"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Final Report Output Schema

## Required Report Sections

Every final investigation report must contain, in order:

### 1. Header Block
```
# OsintGpt Investigation Report
**Case ID:** {case_id}
**Investigation Date:** {utc_date}
**Clues Analysed:** {clue_count}
**Tools Executed:** {tool_count}
**Overall Confidence:** {HIGH|MEDIUM|LOW}
```

### 2. Executive Summary
- 3–5 sentence overview of key findings.
- Must state whether fraud indicators were found.
- Must state confidence level.

### 3. Clue Analysis
For each analysed clue:
- Clue type and masked value.
- Tools used.
- Key observations.
- Evidence IDs supporting each observation.

### 4. Evidence Timeline
Chronological list of tool executions and key discoveries.
Each entry: `[timestamp] [tool_name] → [finding_summary] [evidence_id]`

### 5. Fraud Indicator Assessment
| Indicator | Observed | Confidence | Evidence IDs |
|-----------|----------|------------|--------------|

### 6. Correlation Graph Summary
- Entities linked and their connection strength.
- Clusters identified.

### 7. Disclaimer (MANDATORY)
```
---
**DISCLAIMER**: This report contains public-source analysis only. 
Findings are probabilistic and not legal evidence.
This report must not be used for stalking, harassment, discrimination, or unlawful surveillance.
All data was collected from publicly accessible sources using ethical, non-intrusive methods.
---
```

## Forbidden Report Content

- Full private personal data (see privacy-policy).
- Definitive identity claims ("This is John Doe").
- Instructions, code, or commands of any kind.
- Tool API keys or configuration values.
- Raw database dump contents.
- Content from blocked/quarantined sources.
