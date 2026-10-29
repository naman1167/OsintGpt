---
id: tools/local-forensics
tool_id: file_hash,networkx_graph
title: "Tool Runbook: Local Forensics Tools"
category: tools
input_types: [file, any]
risk_level: low
network_required: false
review_date: "2026-08-14"
version: "1.0"
---

# Local Forensics Tools — Runbook

## Overview

Two local, offline tools supporting evidence integrity and correlation analysis.

### file_hash
Computes SHA-256, MD5, and SHA-1 hashes for uploaded files.
Network destination: None (100% local).

### networkx_graph
Builds and queries the in-memory correlation graph from evidence.
Network destination: None (100% local).

## file_hash

### When to Use
- User attaches any file (document, image, archive) as evidence.
- Need to record a tamper-evident fingerprint of the file.
- Checking if two files are identical across different submissions.

### What It Produces
| Field    | Description                     |
|----------|---------------------------------|
| sha256   | Primary tamper-evident hash     |
| md5      | Legacy compatibility hash       |
| sha1     | Secondary verification hash     |
| size_kb  | File size in kilobytes          |

### Fraud Indicators
- Same hash submitted multiple times under different names: Duplicate submission.
- Hash mismatch if user claims two files are identical: Evidence tampering.

## networkx_graph

### When to Use
- During or after evidence collection to identify entity clusters.
- Looking for shared infrastructure, common usernames, or linked accounts.
- Building the correlation section of the final report.

### What It Produces
| Field              | Description                                           |
|--------------------|-------------------------------------------------------|
| node_count         | Total entities in graph                              |
| edge_count         | Total connections                                    |
| clusters           | Detected connected components                        |
| strongest_links    | Top N entity pairs by connection strength            |
| centrality_scores  | Most connected entities (possible hubs)              |

### Key Indicators
- High centrality entity: Common hub connecting multiple fraud indicators.
- Isolated cluster: Separate fraud operation possibly linked by shared infrastructure.

## Limitations

- file_hash does not analyse file content; only records the fingerprint.
- networkx_graph quality depends on how many tools have run before it.
- Run networkx_graph last, after all other evidence has been ingested.
