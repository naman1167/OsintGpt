import React from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, XCircle, AlertTriangle, Loader2, MinusCircle } from 'lucide-react';
import type { ToolProgressItem, ToolStatus, ToolProgressCardData } from '../../../types/chat';

const StatusIcon: React.FC<{ status: ToolStatus }> = ({ status }) => {
  switch (status) {
    case 'running':
      return <Loader2 className="h-3.5 w-3.5 animate-spin" style={{ color: 'var(--green-primary)' }} />;
    case 'done':
      return <CheckCircle2 className="h-3.5 w-3.5" style={{ color: 'var(--green-primary)' }} />;
    case 'error':
      return <XCircle className="h-3.5 w-3.5" style={{ color: 'var(--text-danger)' }} />;
    case 'needs_human':
      return <AlertTriangle className="h-3.5 w-3.5" style={{ color: 'var(--text-warning)' }} />;
    case 'skipped':
      return <MinusCircle className="h-3.5 w-3.5" style={{ color: 'var(--text-muted)' }} />;
  }
};

const statusText: Record<ToolStatus, string> = {
  running: 'var(--text-secondary)',
  done: 'var(--text-secondary)',
  error: 'var(--text-danger)',
  needs_human: 'var(--text-warning)',
  skipped: 'var(--text-muted)',
};

interface ToolProgressCardProps {
  data: ToolProgressCardData;
}

export const ToolProgressCard: React.FC<ToolProgressCardProps> = ({ data }) => {
  const { items } = data;
  const running = items.filter((i) => i.status === 'running').length;
  const done = items.filter((i) => i.status === 'done').length;
  const isActive = running > 0;

  return (
    <div className="chat-card" style={{ marginTop: 0 }}>
      <div className="chat-card-accent-top" />

      {/* Progress bar */}
      {isActive && (
        <div style={{ padding: '0 16px', paddingTop: 8 }}>
          <div
            className="scan-line"
            style={{ opacity: 0.6 }}
          />
        </div>
      )}

      <div className="chat-card-body" style={{ padding: '10px 16px', display: 'flex', flexDirection: 'column', gap: 6 }}>
        {items.map((item, idx) => (
          <motion.div
            key={item.id}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.04, duration: 0.18 }}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '5px 0',
              borderBottom: idx < items.length - 1 ? '1px solid var(--border-dim)' : 'none',
            }}
          >
            <StatusIcon status={item.status} />
            <span
              style={{
                fontSize: '0.8125rem',
                color: statusText[item.status],
                flex: 1,
              }}
            >
              {item.label}
            </span>
            {item.detail && (
              <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                {item.detail}
              </span>
            )}
          </motion.div>
        ))}

        {isActive && (
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', paddingTop: 4 }}>
            {running} running · {done}/{items.length} complete
          </div>
        )}
      </div>
    </div>
  );
};
