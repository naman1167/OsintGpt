import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { ShieldAlert, AlertTriangle, Check, X, Globe, Server, Clock } from 'lucide-react';
import type { ApprovalCardData } from '../../../types/chat';
import type { ScanPlanItem } from '../../../types';
import { apiClient } from '../../../api/client';

interface ApprovalCardProps {
  data: ApprovalCardData;
  onComplete: () => void;
  onCancel: () => void;
}

export const ApprovalCard: React.FC<ApprovalCardProps> = ({ data, onComplete, onCancel }) => {
  const { plan, convId, scanMode } = data;
  const [selectedIds, setSelectedIds] = useState<string[]>(plan.steps.map((s) => s.id));
  const [confirmed, setConfirmed] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [done, setDone] = useState(false);

  const toggle = (id: string) =>
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );

  const handleApprove = async () => {
    if (!confirmed || selectedIds.length === 0) return;
    try {
      setExecuting(true);
      await apiClient.executeScan(convId, {
        scan_mode: scanMode,
        approved_step_ids: selectedIds,
        confirmed_lawful_authorization: true,
      });
      setDone(true);
      onComplete();
    } catch (err) {
      console.error('[ApprovalCard] execute error:', err);
    } finally {
      setExecuting(false);
    }
  };

  const getStepIcon = (step: ScanPlanItem) =>
    step.type === 'local_tool' ? (
      <Server className="h-3.5 w-3.5" style={{ color: 'var(--green-muted)' }} />
    ) : (
      <Globe className="h-3.5 w-3.5" style={{ color: 'var(--text-info)' }} />
    );

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="chat-card"
      style={{ borderColor: 'rgba(255,200,87,0.2)' }}
    >
      <div className="chat-card-accent-top" style={{ background: 'linear-gradient(90deg, #FFC857, transparent)' }} />

      <div className="chat-card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div
            style={{
              width: 28, height: 28, borderRadius: 8,
              background: 'rgba(255,200,87,0.1)',
              border: '1px solid rgba(255,200,87,0.2)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            <ShieldAlert className="h-3.5 w-3.5" style={{ color: 'var(--text-warning)' }} />
          </div>
          <div>
            <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)' }}>
              External scan approval required
            </p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              {plan.total_steps} outbound checks · {plan.scan_mode}
            </p>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Clock className="h-3.5 w-3.5" style={{ color: 'var(--text-muted)' }} />
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            ~{plan.estimated_duration_seconds}s
          </span>
        </div>
      </div>

      <div className="chat-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {/* Warnings */}
        {plan.warnings.length > 0 && (
          <div
            style={{
              background: 'rgba(255,200,87,0.06)',
              border: '1px solid rgba(255,200,87,0.15)',
              borderRadius: 10,
              padding: '8px 12px',
              display: 'flex', gap: 8, alignItems: 'flex-start',
            }}
          >
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" style={{ color: 'var(--text-warning)', marginTop: 1 }} />
            <div style={{ fontSize: '0.8rem', color: 'var(--text-warning)' }}>
              {plan.warnings.map((w, i) => <p key={i}>{w}</p>)}
            </div>
          </div>
        )}

        {/* Step selection */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {plan.steps.map((step) => {
            const checked = selectedIds.includes(step.id);
            return (
              <div
                key={step.id}
                onClick={() => !done && toggle(step.id)}
                className="step-row"
                style={{
                  cursor: done ? 'default' : 'pointer',
                  borderColor: checked ? 'var(--border-subtle)' : 'var(--border-dim)',
                  opacity: checked ? 1 : 0.45,
                }}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => {}}
                  style={{ accentColor: 'var(--green-primary)', cursor: 'pointer' }}
                />
                {getStepIcon(step)}
                <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)', flex: 1 }}>
                  {step.name}
                </span>
                <span className="badge badge-slate" style={{ fontFamily: 'monospace' }}>
                  {step.indicator_type}
                </span>
                {!step.is_key_configured && step.requires_api_key && (
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-warning)' }}>⚠ no key</span>
                )}
              </div>
            );
          })}
        </div>

        {/* Confirmation checkbox */}
        {!done && (
          <label
            style={{
              display: 'flex', gap: 10, alignItems: 'flex-start',
              padding: '10px 12px',
              background: 'rgba(5,8,6,0.5)',
              border: '1px solid var(--border-dim)',
              borderRadius: 10,
              cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              style={{ accentColor: 'var(--green-primary)', marginTop: 2 }}
            />
            <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              I confirm this is lawful public-source research and adheres to anti-stalking boundaries.
              All data remains on <span style={{ fontFamily: 'monospace', color: 'var(--green-primary)' }}>localhost</span>.
            </span>
          </label>
        )}

        {/* Actions */}
        {done ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.875rem', color: 'var(--green-primary)' }}>
            <Check className="h-4 w-4" />
            Scan approved and running…
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <button
              onClick={handleApprove}
              disabled={!confirmed || selectedIds.length === 0 || executing}
              className="btn-green"
              style={{ flex: 1, justifyContent: 'center' }}
            >
              {executing ? (
                <><div className="spinner" style={{ width: 13, height: 13 }} /> Running…</>
              ) : (
                <><Check className="h-3.5 w-3.5" /> Approve &amp; run {selectedIds.length} checks</>
              )}
            </button>
            <button onClick={onCancel} className="btn-ghost">
              <X className="h-3.5 w-3.5" /> Skip
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
};
