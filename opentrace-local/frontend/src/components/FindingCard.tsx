import React from 'react';
import { Finding, ConfidenceLabel } from '../types';
import { ExternalLink, ShieldCheck, AlertCircle, Info, Hash, Clock, CheckCircle } from 'lucide-react';

interface FindingCardProps {
  finding: Finding;
}

export const FindingCard: React.FC<FindingCardProps> = ({ finding }) => {
  const getBadgeStyle = (label: ConfidenceLabel) => {
    switch (label) {
      case 'corroborated':
        return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
      case 'observed':
        return 'bg-sky-500/10 text-sky-400 border-sky-500/30';
      case 'possible_lead':
        return 'bg-amber-500/10 text-amber-400 border-amber-500/30';
      case 'contradicted':
        return 'bg-rose-500/10 text-rose-400 border-rose-500/30';
      default:
        return 'bg-slate-500/10 text-slate-400 border-slate-500/30';
    }
  };

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 transition-all hover:border-slate-700 shadow-sm">
      {/* Top Meta Bar */}
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <span
            className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${getBadgeStyle(
              finding.confidence_label
            )}`}
          >
            {finding.confidence_label}
          </span>
          <span className="text-xs font-semibold text-slate-300">
            {finding.provider.toUpperCase()} <span className="text-slate-500 font-normal">({finding.category})</span>
          </span>
        </div>

        <div className="flex items-center gap-2 text-[11px] text-slate-500 font-mono">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {new Date(finding.observed_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        </div>
      </div>

      {/* Observed Factual Text */}
      <p className="text-sm font-medium text-slate-100 mb-2 leading-relaxed">
        {finding.observed_value}
      </p>

      {/* Direct Source Link if present */}
      {finding.source_url && (
        <div className="mb-2">
          <a
            href={finding.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-xs text-sky-400 hover:text-sky-300 transition-colors font-mono break-all"
          >
            <span>{finding.source_url}</span>
            <ExternalLink className="h-3 w-3 shrink-0" />
          </a>
        </div>
      )}

      {/* Confidence Reason & Disclaimer */}
      <div className="mt-3 pt-2.5 border-t border-slate-800/80 text-xs text-slate-400 space-y-1">
        <p className="flex items-start gap-1.5">
          <Info className="h-3.5 w-3.5 text-slate-500 shrink-0 mt-0.5" />
          <span>{finding.confidence_reason}</span>
        </p>

        {finding.warnings.map((w, idx) => (
          <p key={idx} className="flex items-start gap-1.5 text-amber-400/90 text-[11px]">
            <AlertCircle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
            <span>{w}</span>
          </p>
        ))}

        <div className="pt-1 flex items-center justify-between text-[10px] text-slate-500">
          <span>Target Hash: {finding.input_hash.slice(0, 12)}...</span>
          <span className="bg-slate-800/80 px-2 py-0.5 rounded text-slate-400 font-mono">
            identity_claim=false
          </span>
        </div>
      </div>
    </div>
  );
};
