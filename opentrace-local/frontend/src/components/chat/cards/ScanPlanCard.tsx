import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Play, Globe, Server, Clock, AlertTriangle, Check, X } from 'lucide-react';
import type { ScanPlanCardData } from '../../../types/chat';
import type { ScanPlanItem } from '../../../types';
import { apiClient } from '../../../api/client';

interface ScanPlanCardProps {
  data: ScanPlanCardData;
  onScanComplete: () => void;
}

export const ScanPlanCard: React.FC<ScanPlanCardProps> = ({ data, onScanComplete }) => {
  const { plan, convId } = data;
  const [executing, setExecuting] = useState(false);
  const [done, setDone] = useState(false);

  const handleRun = async () => {
    if (executing || done) return;
    try {
      setExecuting(true);
      await apiClient.executeScan(convId, {
        scan_mode: plan.scan_mode,
        approved_step_ids: plan.steps.map((s) => s.id),
        confirmed_lawful_authorization: true,
      });
      setDone(true);
      onScanComplete();
    } catch (err) {
      console.error('[ScanPlanCard] run error:', err);
    } finally {
      setExecuting(false);
    }
  };

  const getIcon = (step: ScanPlanItem) =>
    step.type === 'local_tool'
      ? <Server style={{ width: 12, height: 12, color: 'var(--green-muted)' }} />
      : <Globe style={{ width: 12, height: 12, color: 'var(--text-info)' }} />;

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="chat-card"
    >
      <div className="chat-card-accent-top" />

      <div className="chat-card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ width: 26, height: 26, borderRadius: 8, background: 'rgba(84,245,141,0.1)', border: '1px solid var(--border-subtle)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Play style={{ width: 13, height: 13, color: 'var(--green-primary)' }} />
          </div>
          <div>
            <p style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>
              Proposed checks
            </p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: 0 }}>
              {plan.total_steps} steps · {plan.scan_mode}
            </p>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Clock style={{ width: 12, height: 12, color: 'var(--text-muted)' }} />
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>~{plan.estimated_duration_seconds}s</span>
        </div>
      </div>

      <div className="chat-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {/* Steps */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
          {plan.steps.map((step, idx) => (
            <motion.div
              key={step.id}
              initial={{ opacity: 0, x: -4 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: idx * 0.05, duration: 0.15 }}
              className="step-row"
            >
              {getIcon(step)}
              <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', flex: 1 }}>
                {step.name}
              </span>
              <span className="badge badge-slate" style={{ fontFamily: 'monospace', fontSize: '0.65rem' }}>
                {step.indicator_type}
              </span>
              {!step.is_key_configured && step.requires_api_key && (
                <AlertTriangle style={{ width: 12, height: 12, color: 'var(--text-warning)' }} aria-label="No API key configured" />
              )}
            </motion.div>
          ))}
        </div>

        {/* Action */}
        {done ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.875rem', color: 'var(--green-primary)', paddingTop: 4 }}>
            <Check style={{ width: 14, height: 14 }} />
            Running — results will appear shortly…
          </div>
        ) : (
          <div style={{ display: 'flex', gap: 8, paddingTop: 4 }}>
            <button
              onClick={handleRun}
              disabled={executing}
              className="btn-green"
              style={{ flex: 1, justifyContent: 'center' }}
            >
              {executing ? (
                <><div className="spinner" style={{ width: 12, height: 12 }} /> Running…</>
              ) : (
                <><Play style={{ width: 13, height: 13 }} /> Run {plan.total_steps} checks</>
              )}
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
};
