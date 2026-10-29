import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, ChevronDown, ChevronUp, ExternalLink, Info, AlertCircle, Clock } from 'lucide-react';
import type { FindingsCardData } from '../../../types/chat';
import type { Finding, ConfidenceLabel } from '../../../types';

const confidenceBadge: Record<ConfidenceLabel, string> = {
  corroborated: 'badge-bright',
  observed:     'badge-green',
  possible_lead:'badge-amber',
  unverified:   'badge-slate',
  contradicted: 'badge-red',
};

const confidenceLabel: Record<ConfidenceLabel, string> = {
  corroborated: 'Corroborated',
  observed:     'Observed',
  possible_lead:'Possible lead',
  unverified:   'Unverified',
  contradicted: 'Contradicted',
};

const MiniCard: React.FC<{ finding: Finding; idx: number }> = ({ finding, idx }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: idx * 0.06, duration: 0.2 }}
      style={{
        borderRadius: 12,
        border: '1px solid var(--border-subtle)',
        background: 'rgba(5,8,6,0.5)',
        overflow: 'hidden',
      }}
    >
      {/* Top */}
      <div style={{ padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 6 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span className={`badge ${confidenceBadge[finding.confidence_label]}`}>
              {confidenceLabel[finding.confidence_label]}
            </span>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              {finding.provider}
            </span>
          </div>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'monospace', display: 'flex', alignItems: 'center', gap: 4 }}>
            <Clock style={{ width: 11, height: 11 }} />
            {new Date(finding.observed_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        </div>

        <p style={{ fontSize: '0.875rem', color: 'var(--text-primary)', lineHeight: 1.6 }}>
          {finding.observed_value}
        </p>

        {finding.source_url && (
          <a
            href={finding.source_url}
            target="_blank"
            rel="noopener noreferrer"
            style={{
              display: 'inline-flex', alignItems: 'center', gap: 4,
              fontSize: '0.75rem', color: 'var(--text-info)',
              fontFamily: 'monospace', textDecoration: 'none',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              maxWidth: '100%',
            }}
          >
            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {finding.source_url.slice(0, 70)}{finding.source_url.length > 70 ? '…' : ''}
            </span>
            <ExternalLink style={{ width: 11, height: 11, flexShrink: 0 }} />
          </a>
        )}
      </div>

      {/* Expand / collapse detail */}
      <div
        onClick={() => setExpanded(!expanded)}
        style={{
          display: 'flex', alignItems: 'center', gap: 6,
          padding: '6px 14px',
          borderTop: '1px solid var(--border-dim)',
          cursor: 'pointer',
          fontSize: '0.75rem', color: 'var(--text-muted)',
        }}
      >
        {expanded ? <ChevronUp style={{ width: 12, height: 12 }} /> : <ChevronDown style={{ width: 12, height: 12 }} />}
        {expanded ? 'Hide detail' : 'View detail'}
        <span style={{ marginLeft: 'auto', fontFamily: 'monospace' }}>
          identity not independently verified
        </span>
      </div>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22 }}
            style={{ overflow: 'hidden' }}
          >
            <div style={{ padding: '8px 14px 12px', display: 'flex', flexDirection: 'column', gap: 6 }}>
              {finding.confidence_reason && (
                <p style={{ display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                  <Info style={{ width: 13, height: 13, flexShrink: 0, marginTop: 2 }} />
                  {finding.confidence_reason}
                </p>
              )}
              {finding.warnings.map((w, i) => (
                <p key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: '0.78rem', color: 'var(--text-warning)' }}>
                  <AlertCircle style={{ width: 12, height: 12, flexShrink: 0, marginTop: 2 }} />
                  {w}
                </p>
              ))}
              <p style={{ fontFamily: 'monospace', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                hash: {finding.input_hash.slice(0, 14)}… · identity_claim=false
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};

interface FindingsCardProps {
  data: FindingsCardData;
}

export const FindingsCard: React.FC<FindingsCardProps> = ({ data }) => {
  const { findings } = data;
  const [expanded, setExpanded] = useState(false);
  const visible = expanded ? findings : findings.slice(0, 4);

  const stats = {
    success: findings.filter((f) => f.status === 'success').length,
    empty:   findings.filter((f) => f.status === 'empty').length,
    error:   findings.filter((f) => ['error', 'not_configured', 'rate_limited'].includes(f.status)).length,
  };

  return (
    <div className="chat-card">
      <div className="chat-card-accent-top" />
      <div className="chat-card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div
            style={{
              width: 28, height: 28, borderRadius: 8,
              background: 'rgba(84,245,141,0.1)', border: '1px solid var(--border-subtle)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            <Sparkles style={{ width: 14, height: 14, color: 'var(--green-primary)' }} />
          </div>
          <div>
            <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)' }}>
              Check results
            </p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{findings.length} results</p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {stats.success > 0 && <span className="badge badge-green">{stats.success} found</span>}
          {stats.empty > 0 && <span className="badge badge-slate">{stats.empty} empty</span>}
          {stats.error > 0 && <span className="badge badge-red">{stats.error} errors</span>}
        </div>
      </div>

      {findings.length === 0 ? (
        <div className="chat-card-body" style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)', fontSize: '0.875rem' }}>
          No results yet — run a check first.
        </div>
      ) : (
        <div className="chat-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {visible.map((f, i) => <MiniCard key={f.id} finding={f} idx={i} />)}
          {findings.length > 4 && (
            <button
              onClick={() => setExpanded(!expanded)}
              className="btn-ghost"
              style={{ width: '100%', justifyContent: 'center', fontSize: '0.8rem' }}
            >
              {expanded ? (
                <><ChevronUp style={{ width: 14, height: 14 }} /> Collapse</>
              ) : (
                <><ChevronDown style={{ width: 14, height: 14 }} /> +{findings.length - 4} more results</>
              )}
            </button>
          )}
        </div>
      )}
    </div>
  );
};
