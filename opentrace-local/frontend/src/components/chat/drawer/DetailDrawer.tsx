import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X, Share2, FileText, BarChart2, Clock, Wrench, Download, Trash2, ExternalLink, FileJson, FileCode2, Package
} from 'lucide-react';
import type { DrawerState, DrawerTab } from '../../../types/chat';
import { EvidenceGraphView } from '../../EvidenceGraphView';
import { apiClient } from '../../../api/client';
import type { ProviderMetadata, Finding, CorrelationGraph } from '../../../types';

interface DetailDrawerProps {
  state: DrawerState;
  onClose: () => void;
  onTabChange: (tab: DrawerTab) => void;
}

const TABS: { id: DrawerTab; label: string; Icon: React.ElementType }[] = [
  { id: 'sources',   label: 'Sources',    Icon: Share2 },
  { id: 'evidence',  label: 'Evidence',   Icon: FileText },
  { id: 'graph',     label: 'Graph',      Icon: BarChart2 },
  { id: 'timeline',  label: 'Timeline',   Icon: Clock },
  { id: 'tools',     label: 'Tools',      Icon: Wrench },
  { id: 'export',    label: 'Export',     Icon: Download },
  { id: 'retention', label: 'Data',       Icon: Trash2 },
];

export const DetailDrawer: React.FC<DetailDrawerProps> = ({ state, onClose, onTabChange }) => {
  const [providers, setProviders] = useState<ProviderMetadata[]>([]);

  // Escape key closes
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  const loadProviders = useCallback(async () => {
    try {
      const data = await apiClient.getProviders();
      setProviders(data);
    } catch { /* silent */ }
  }, []);

  useEffect(() => {
    if (state.tab === 'tools') loadProviders();
  }, [state.tab, loadProviders]);

  return (
    <motion.div
      initial={{ x: 60, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 60, opacity: 0 }}
      transition={{ duration: 0.22, ease: 'easeOut' }}
      className="detail-drawer"
      role="dialog"
      aria-label="Detail panel"
    >
      {/* Header */}
      <div
        style={{
          padding: '14px 16px',
          borderBottom: '1px solid var(--border-dim)',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          flexShrink: 0,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--green-primary)', boxShadow: '0 0 6px var(--green-primary)' }} />
          <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)' }}>
            Analysis details
          </span>
        </div>
        <button onClick={onClose} className="composer-icon-btn" aria-label="Close drawer">
          <X style={{ width: 16, height: 16 }} />
        </button>
      </div>

      {/* Tab bar */}
      <div
        style={{
          display: 'flex', overflowX: 'auto', gap: 2, padding: '8px 8px 0',
          borderBottom: '1px solid var(--border-dim)', flexShrink: 0,
        }}
      >
        {TABS.map(({ id, label, Icon }) => (
          <button
            key={id}
            onClick={() => onTabChange(id)}
            className={`drawer-tab ${state.tab === id ? 'active' : ''}`}
          >
            <Icon style={{ width: 12, height: 12, display: 'inline', marginRight: 4 }} />
            {label}
          </button>
        ))}
      </div>

      {/* Body */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 16 }}>
        <AnimatePresence mode="wait">
          <motion.div
            key={state.tab}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.18 }}
          >
            {state.tab === 'graph' && (
              <GraphTab graph={state.graph ?? null} />
            )}
            {state.tab === 'sources' && (
              <SourcesTab findings={state.findings ?? []} />
            )}
            {state.tab === 'evidence' && (
              <EvidenceTab findings={state.findings ?? []} />
            )}
            {state.tab === 'timeline' && (
              <TimelineTab findings={state.findings ?? []} />
            )}
            {state.tab === 'tools' && (
              <ToolsTab providers={providers} />
            )}
            {state.tab === 'export' && (
              <ExportTab convId={state.convId} />
            )}
            {state.tab === 'retention' && (
              <RetentionTab convId={state.convId} />
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </motion.div>
  );
};

/* ── Tab panels ─────────────────────────────────────────────────────────── */

const Empty: React.FC<{ icon: React.ElementType; label: string; hint?: string }> = ({ icon: Icon, label, hint }) => (
  <div style={{ textAlign: 'center', padding: '48px 0' }}>
    <Icon style={{ width: 36, height: 36, color: 'var(--text-muted)', margin: '0 auto 12px' }} />
    <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: 4 }}>{label}</p>
    {hint && <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{hint}</p>}
  </div>
);

const GraphTab: React.FC<{ graph: CorrelationGraph | null }> = ({ graph }) => {
  if (!graph || graph.nodes.length === 0) {
    return <Empty icon={BarChart2} label="No graph data yet" hint="Run a check to generate correlation links." />;
  }
  return <EvidenceGraphView graph={graph} />;
};

const SourcesTab: React.FC<{ findings: Finding[] }> = ({ findings }) => {
  const withSources = findings.filter((f) => f.source_url && f.status === 'success');
  if (withSources.length === 0) {
    return <Empty icon={Share2} label="No sources yet" hint="Sources appear after checks complete." />;
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {withSources.map((f) => (
        <a
          key={f.id}
          href={f.source_url!}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: 'flex', alignItems: 'flex-start', gap: 10,
            padding: '10px 12px',
            background: 'var(--bg-card)', borderRadius: 10,
            border: '1px solid var(--border-subtle)',
            textDecoration: 'none', transition: 'border-color 0.15s',
          }}
        >
          <ExternalLink style={{ width: 14, height: 14, color: 'var(--text-info)', flexShrink: 0, marginTop: 2 }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <p style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>{f.provider}</p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-info)', fontFamily: 'monospace', margin: '2px 0 0', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {f.source_url}
            </p>
          </div>
        </a>
      ))}
    </div>
  );
};

const EvidenceTab: React.FC<{ findings: Finding[] }> = ({ findings }) => {
  const success = findings.filter((f) => f.status === 'success');
  if (success.length === 0) {
    return <Empty icon={FileText} label="No evidence collected" hint="Evidence accumulates as checks complete." />;
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {success.map((f) => (
        <div key={f.id} style={{ padding: '10px 12px', background: 'var(--bg-card)', borderRadius: 10, border: '1px solid var(--border-dim)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 4 }}>
            <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--green-muted)', textTransform: 'uppercase' }}>{f.provider}</span>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'monospace' }}>
              {new Date(f.observed_at).toLocaleDateString()}
            </span>
          </div>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-primary)', margin: 0, lineHeight: 1.55 }}>{f.observed_value}</p>
          <p style={{ fontFamily: 'monospace', fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: 4 }}>identity_claim=false</p>
        </div>
      ))}
    </div>
  );
};

const TimelineTab: React.FC<{ findings: Finding[] }> = ({ findings }) => {
  const sorted = [...findings].sort((a, b) => new Date(a.observed_at).getTime() - new Date(b.observed_at).getTime());
  if (sorted.length === 0) {
    return <Empty icon={Clock} label="No timeline data" hint="Timeline builds as checks complete." />;
  }
  return (
    <div style={{ position: 'relative', paddingLeft: 20 }}>
      <div style={{ position: 'absolute', left: 7, top: 0, bottom: 0, width: 1, background: 'var(--border-subtle)' }} />
      {sorted.map((f, i) => (
        <div key={f.id} style={{ position: 'relative', paddingLeft: 16, paddingBottom: 14 }}>
          <div style={{ position: 'absolute', left: -5, top: 3, width: 8, height: 8, borderRadius: '50%', background: f.status === 'success' ? 'var(--green-primary)' : 'var(--text-muted)', border: '1px solid var(--bg-void)' }} />
          <p style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'monospace', margin: '0 0 2px' }}>
            {new Date(f.observed_at).toLocaleString()}
          </p>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-primary)', margin: 0 }}>
            <strong style={{ color: 'var(--text-secondary)' }}>{f.provider}</strong>
            {' '}— {f.observed_value.slice(0, 80)}{f.observed_value.length > 80 ? '…' : ''}
          </p>
        </div>
      ))}
    </div>
  );
};

const ToolsTab: React.FC<{ providers: ProviderMetadata[] }> = ({ providers }) => {
  if (providers.length === 0) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {[...Array(4)].map((_, i) => (
          <div key={i} className="skeleton" style={{ height: 48, borderRadius: 10 }} />
        ))}
      </div>
    );
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {providers.map((p) => (
        <div key={p.name} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, padding: '10px 12px', background: 'var(--bg-card)', border: '1px solid var(--border-dim)', borderRadius: 10 }}>
          <div>
            <p style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>{p.name}</p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: '2px 0 0', fontFamily: 'monospace' }}>{p.type}</p>
          </div>
          <span className={`badge ${p.status === 'configured' || p.status === 'implemented' ? 'badge-green' : p.status === 'not_configured' || p.status === 'disabled' ? 'badge-slate' : 'badge-amber'}`}>
            {p.status}
          </span>
        </div>
      ))}
    </div>
  );
};

const ExportTab: React.FC<{ convId: string }> = ({ convId }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
    <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: 8, lineHeight: 1.55 }}>
      Download the collected evidence in multiple formats.
    </p>

    {[
      { href: apiClient.getHtmlReportUrl(convId), Icon: FileCode2, label: 'HTML Report', hint: 'Full briefing with all findings', color: 'var(--text-info)' },
      { href: apiClient.getJsonExportUrl(convId), Icon: FileJson, label: 'JSON Export', hint: 'Machine-readable structured evidence', color: 'var(--green-primary)' },
    ].map(({ href, Icon, label, hint, color }) => (
      <a
        key={label}
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        style={{
          display: 'flex', alignItems: 'center', gap: 12,
          padding: '12px 14px',
          background: 'var(--bg-card)', border: '1px solid var(--border-subtle)',
          borderRadius: 12, textDecoration: 'none',
          transition: 'border-color 0.15s',
        }}
      >
        <div style={{ width: 34, height: 34, borderRadius: 8, background: 'rgba(84,245,141,0.08)', border: '1px solid var(--border-subtle)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Icon style={{ width: 16, height: 16, color }} />
        </div>
        <div style={{ flex: 1 }}>
          <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>{label}</p>
          <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: '2px 0 0' }}>{hint}</p>
        </div>
        <Download style={{ width: 14, height: 14, color: 'var(--text-muted)' }} />
      </a>
    ))}

    <div
      style={{
        display: 'flex', alignItems: 'center', gap: 12,
        padding: '12px 14px',
        background: 'rgba(84,245,141,0.04)', border: '1px solid var(--border-subtle)',
        borderRadius: 12, cursor: 'pointer', transition: 'border-color 0.15s',
      }}
      onClick={() => window.open(apiClient.getJsonExportUrl(convId), '_blank')}
    >
      <div style={{ width: 34, height: 34, borderRadius: 8, background: 'rgba(84,245,141,0.08)', border: '1px solid var(--border-subtle)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Package style={{ width: 16, height: 16, color: 'var(--green-primary)' }} />
      </div>
      <div style={{ flex: 1 }}>
        <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Evidence report</p>
        <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: '2px 0 0' }}>Formatted for reporting purposes</p>
      </div>
      <Download style={{ width: 14, height: 14, color: 'var(--text-muted)' }} />
    </div>
  </div>
);

const RetentionTab: React.FC<{ convId: string }> = ({ convId }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
    <div style={{ padding: '12px 14px', background: 'rgba(255,107,118,0.05)', border: '1px solid rgba(255,107,118,0.15)', borderRadius: 12 }}>
      <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-danger)', margin: '0 0 4px' }}>Retention &amp; Deletion</p>
      <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: 0, lineHeight: 1.55 }}>
        Evidence is retained for 24 hours by default. Permanent deletion removes all findings, indicators, and metadata. This cannot be undone.
      </p>
    </div>
    <button
      onClick={() => {
        if (window.confirm('Permanently delete all data for this conversation? This cannot be undone.')) {
          apiClient.deleteInvestigation(convId).then(() => window.location.reload());
        }
      }}
      style={{
        display: 'flex', alignItems: 'center', gap: 8,
        padding: '10px 14px', borderRadius: 10,
        background: 'rgba(255,107,118,0.08)', border: '1px solid rgba(255,107,118,0.2)',
        color: 'var(--text-danger)', cursor: 'pointer',
        fontSize: '0.8rem', fontWeight: 600,
      }}
    >
      <Trash2 style={{ width: 14, height: 14 }} />
      Permanently delete this conversation
    </button>
    <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', lineHeight: 1.55 }}>
      Only local data is stored. No data is transmitted externally without explicit approval for each outbound check.
    </p>
  </div>
);
