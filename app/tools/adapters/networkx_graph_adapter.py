from typing import Any

import networkx as nx

from app.db import SessionLocal
from app.models import Case, Evidence, Relationship, TargetInput
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class NetworkXGraphAdapter(OSINTToolProvider):
    """
    Adapter for local graph compilation and link analysis using NetworkX.
    Maps evidence nodes, target clues, and verified relationships into a structured graph dataset.
    """

    metadata = OSINTToolMetadata(
        name="networkx_graph",
        display_name="NetworkX Evidence Relationship Graph",
        description="Local compilation of evidence nodes, clues, and verified relationships into an interactive link graph.",
        supported_inputs=["case_id"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://networkx.org/",
        privacy_notes="100% local database graph computation. No data is transmitted externally.",
        limitations_disclaimer="Graph edges reflect investigator-verified links and algorithmic clue associations; graph density does not automatically prove culpability.",
    )

    async def health_check(self) -> bool:
        """
        Validates local NetworkX availability.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Builds the case link graph from evidence and relationships.
        """
        raw_case_id = tool_input.value.strip()

        try:
            case_id = int(raw_case_id)
        except ValueError:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="case_id",
                input_value=raw_case_id,
                error_message=f"Invalid Case ID '{raw_case_id}'. Must be an integer.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        db = SessionLocal()
        try:
            case = db.query(Case).filter(Case.id == case_id).first()
            if not case:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type="case_id",
                    input_value=raw_case_id,
                    error_message=f"Case #{case_id} not found.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            clues = db.query(TargetInput).filter(TargetInput.case_id == case_id).all()
            evidence_items = db.query(Evidence).filter(Evidence.case_id == case_id).all()
            relationships = db.query(Relationship).filter(Relationship.case_id == case_id).all()

            # Build NetworkX graph
            graph = nx.DiGraph()

            # Add Clue nodes
            for clue in clues:
                node_id = f"clue_{clue.id}"
                graph.add_node(
                    node_id,
                    label=clue.original_value,
                    node_type="clue",
                    clue_type=clue.type,
                    db_id=clue.id,
                )

            # Add Evidence nodes
            for ev in evidence_items:
                node_id = f"ev_{ev.id}"
                graph.add_node(
                    node_id,
                    label=ev.title or f"Evidence #{ev.id}",
                    node_type="evidence",
                    source_type=ev.source_type,
                    confidence=ev.confidence,
                    status=ev.status,
                    verification_status=ev.verification_status,
                    db_id=ev.id,
                )

            # Add Relationship edges
            for rel in relationships:
                u = f"ev_{rel.from_evidence_id}"
                v = f"ev_{rel.to_evidence_id}"
                # Only add edge if both endpoints exist
                if graph.has_node(u) and graph.has_node(v):
                    graph.add_edge(
                        u,
                        v,
                        relationship_type=rel.relationship_type,
                        reason=rel.reason,
                        confidence=rel.confidence,
                        human_verified=rel.human_verified,
                    )

            node_count = graph.number_of_nodes()
            edge_count = graph.number_of_edges()
            density = round(nx.density(graph), 4) if node_count > 1 else 0.0
            weakly_connected = nx.number_weakly_connected_components(graph) if node_count > 0 else 0

            nodes_data = [{"id": n, **graph.nodes[n]} for n in graph.nodes()]
            edges_data = [{"source": u, "target": v, **graph.edges[u, v]} for u, v in graph.edges()]

        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="case_id",
                input_value=raw_case_id,
                error_message=f"Failed to compile relationship graph: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )
        finally:
            db.close()

        snippet = (
            f"Case #{case_id} Graph: {node_count} Nodes ({len(clues)} Clues, {len(evidence_items)} Evidence) | "
            f"{edge_count} Edges (Relationships) | Density: {density} | Components: {weakly_connected}"
        )

        normalized_fields: dict[str, Any] = {
            "case_id": case_id,
            "node_count": node_count,
            "edge_count": edge_count,
            "density": density,
            "weakly_connected_components": weakly_connected,
            "nodes": nodes_data,
            "edges": edges_data,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Graph edges represent documented evidentiary relationships, not autonomous correlation.",
            "Isolated nodes indicate unlinked evidence leads requiring further human investigation.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"local://graph/case_{case_id}",
            source_domain="local",
            source_type="graph_analysis",
            title=f"Relationship Graph: Case #{case_id} ({node_count} Nodes, {edge_count} Edges)",
            snippet_or_excerpt=snippet,
            raw_data=normalized_fields,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="3.0.0",
            status="success",
            input_type="case_id",
            input_value=raw_case_id,
            evidence_items=[evidence_item],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )
