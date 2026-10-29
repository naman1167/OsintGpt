"""
OpenTrace Local — Safe Correlation Graph Builder.

Constructs graph nodes and relationships based strictly on direct factual links,
shared hashes, exact strings, and source references.
Enforces identity_claim=False on all relationships.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.schemas.finding import NormalizedFinding


class GraphNode(BaseModel):
    id: str
    label: str
    type: str  # indicator, url, domain, profile, metadata, provider_finding
    category: str
    data: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str
    relation_type: str  # exact_match, source_link, shared_hash, observed_by
    provider: str
    confidence: str
    identity_claim: bool = False


class CorrelationGraph(BaseModel):
    investigation_id: str
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


def build_correlation_graph(
    investigation_id: str,
    indicators: list[dict[str, Any]],
    findings: list[NormalizedFinding],
) -> CorrelationGraph:
    """
    Assembles a source-backed correlation network without making physical identity claims.
    """
    nodes_dict: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []

    # 1. Create Indicator Nodes
    for ind in indicators:
        node_id = f"ind_{ind['id']}"
        nodes_dict[node_id] = GraphNode(
            id=node_id,
            label=f"{ind['type']}: {ind['normalized_value']}",
            type="indicator",
            category=ind["type"],
            data={"raw_value": ind["raw_value"], "hash": ind.get("value_hash", "")},
        )

    # 2. Process Findings into Nodes & Edges
    for f in findings:
        if f.status != "success":
            continue

        ind_node_id = f"ind_{f.indicator_id}"
        finding_node_id = f"find_{f.id}"

        # Create finding node
        nodes_dict[finding_node_id] = GraphNode(
            id=finding_node_id,
            label=f"{f.provider}: {f.observed_value[:35]}...",
            type="provider_finding",
            category=f.category,
            data={
                "provider": f.provider,
                "confidence": f.confidence_label,
                "source_url": f.source_url,
            },
        )

        # Edge from indicator to finding
        edges.append(
            GraphEdge(
                id=f"edge_{f.indicator_id}_{f.id}",
                source=ind_node_id,
                target=finding_node_id,
                label=f"Observed via {f.provider}",
                relation_type="observed_by",
                provider=f.provider,
                confidence=f.confidence_label,
                identity_claim=False,
            )
        )

        # If source URL exists, create a URL node and link
        if f.source_url:
            url_node_id = f"url_{abs(hash(f.source_url))}"
            if url_node_id not in nodes_dict:
                nodes_dict[url_node_id] = GraphNode(
                    id=url_node_id,
                    label=f.source_url[:40],
                    type="url",
                    category="url",
                    data={"url": f.source_url},
                )
            edges.append(
                GraphEdge(
                    id=f"edge_link_{f.id}_{url_node_id}",
                    source=finding_node_id,
                    target=url_node_id,
                    label="Public Source Link",
                    relation_type="source_link",
                    provider=f.provider,
                    confidence=f.confidence_label,
                    identity_claim=False,
                )
            )

    return CorrelationGraph(
        investigation_id=investigation_id,
        nodes=list(nodes_dict.values()),
        edges=edges,
    )
