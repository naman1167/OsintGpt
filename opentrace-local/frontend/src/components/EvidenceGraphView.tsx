import React, { useState } from 'react';
import { CorrelationGraph, GraphNode, GraphEdge } from '../types';
import { Share2, Globe, Database, FileText, Info } from 'lucide-react';

interface EvidenceGraphViewProps {
  graph: CorrelationGraph;
}

export const EvidenceGraphView: React.FC<EvidenceGraphViewProps> = ({ graph }) => {
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  if (!graph.nodes || graph.nodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center border border-dashed border-slate-800 rounded-2xl bg-slate-950/40">
        <Share2 className="h-10 w-10 text-slate-600 mb-3" />
        <h4 className="text-sm font-semibold text-slate-300">No Graph Relationships Yet</h4>
        <p className="text-xs text-slate-500 max-w-sm mt-1">
          Run scans against investigation clues to construct a source-backed technical correlation network.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Graph Summary Metrics */}
      <div className="flex items-center justify-between bg-slate-900/60 border border-slate-800 p-4 rounded-xl">
        <div className="flex items-center gap-4 text-xs text-slate-300">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-sky-400"></span>
            <strong>{graph.nodes.length}</strong> Nodes (Indicators & Observations)
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-indigo-400"></span>
            <strong>{graph.edges.length}</strong> Direct Source Links
          </span>
        </div>
        <span className="text-[11px] text-slate-500 font-mono">identity_claim: false</span>
      </div>

      {/* Node Grid Visualization */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {graph.nodes.map((node) => {
          const isSelected = selectedNode?.id === node.id;
          const connectedEdges = graph.edges.filter(
            (e) => e.source === node.id || e.target === node.id
          );

          return (
            <div
              key={node.id}
              onClick={() => setSelectedNode(node)}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                isSelected
                  ? 'border-sky-500 bg-sky-500/10 shadow-lg shadow-sky-500/10'
                  : 'border-slate-800 bg-slate-900/50 hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-slate-800 text-sky-400">
                  {node.type}
                </span>
                <span className="text-[11px] text-slate-500 font-mono">
                  {connectedEdges.length} connections
                </span>
              </div>
              <p className="text-sm font-semibold text-slate-100 break-words mb-2">
                {node.label}
              </p>
              <div className="text-[11px] text-slate-400">
                Category: <span className="text-slate-300">{node.category}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Selected Node Details Drawer */}
      {selectedNode && (
        <div className="rounded-xl border border-sky-500/30 bg-slate-900 p-4">
          <div className="flex items-center justify-between mb-2">
            <h4 className="text-sm font-bold text-slate-100 flex items-center gap-2">
              <Info className="h-4 w-4 text-sky-400" />
              Node Details: {selectedNode.label}
            </h4>
            <button
              onClick={() => setSelectedNode(null)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Close
            </button>
          </div>
          <pre className="text-xs font-mono bg-slate-950 p-3 rounded-lg text-slate-300 overflow-x-auto">
            {JSON.stringify(selectedNode.data, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
};
