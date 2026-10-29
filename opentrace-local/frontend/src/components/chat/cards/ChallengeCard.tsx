import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { ShieldAlert, ExternalLink, CheckCircle2, XCircle, Clock, Eye } from 'lucide-react';
import type { ChallengeCardData } from '../../../types/chat';
import type { Challenge } from '../../../types';
import { apiClient } from '../../../api/client';

interface ChallengeCardProps {
  data: ChallengeCardData;
  onResolved: () => void;
}

export const ChallengeCard: React.FC<ChallengeCardProps> = ({ data, onResolved }) => {
  const { challenges, convId } = data;
  const pending = challenges.filter((c: Challenge) => c.status === 'awaiting_human_verification');
  const [manualAnswer, setManualAnswer] = useState<Record<string, string>>({});
  const [resolving, setResolving] = useState<string | null>(null);

  if (pending.length === 0) return null;

  const handleResolve = async (id: string) => {
    try {
      setResolving(id);
      await apiClient.resolveChallenge(convId, id, manualAnswer[id]);
      onResolved();
    } catch (err) {
      console.error('[ChallengeCard] resolve error:', err);
    } finally {
      setResolving(null);
    }
  };

  const handleCancel = async (id: string) => {
    try {
      await apiClient.cancelChallenge(convId, id);
      onResolved();
    } catch (err) {
      console.error('[ChallengeCard] cancel error:', err);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="chat-card"
      style={{ borderColor: 'rgba(255,200,87,0.2)', background: 'rgba(20,16,5,0.7)' }}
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
            <ShieldAlert style={{ width: 14, height: 14, color: '#FFC857' }} />
          </div>
          <div>
            <p style={{ fontSize: '0.875rem', fontWeight: 600, color: '#FFC857' }}>
              Manual verification required
            </p>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              {pending.length} source{pending.length > 1 ? 's' : ''} need human completion
            </p>
          </div>
        </div>
        <div className="typing-dots">
          <div className="typing-dot" style={{ background: '#FFC857' }} />
          <div className="typing-dot" style={{ background: '#FFC857' }} />
          <div className="typing-dot" style={{ background: '#FFC857' }} />
        </div>
      </div>

      <div className="chat-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <p style={{ fontSize: '0.8125rem', color: 'rgba(255,200,87,0.7)', lineHeight: 1.55 }}>
          A source requires human verification. Complete it as you normally would in a browser.
          The system never automates CAPTCHA — only you can solve it.
        </p>

        {pending.map((challenge: Challenge) => (
          <div
            key={challenge.id}
            style={{
              padding: 14,
              borderRadius: 12,
              border: '1px solid rgba(255,200,87,0.12)',
              background: 'rgba(255,200,87,0.03)',
              display: 'flex', flexDirection: 'column', gap: 10,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="badge badge-amber">{challenge.challenge_type.replace('_', ' ')}</span>
                <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                  {challenge.provider}
                </span>
              </div>
              {challenge.expires_at && (
                <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  <Clock style={{ width: 12, height: 12 }} />
                  {new Date(challenge.expires_at).toLocaleTimeString()}
                </span>
              )}
            </div>

            {challenge.target_url && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <a
                  href={challenge.target_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-outline"
                  style={{ fontSize: '0.8rem', gap: 6 }}
                >
                  <ExternalLink style={{ width: 13, height: 13 }} />
                  Open in browser
                </a>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'monospace', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {challenge.target_url.slice(0, 50)}
                </span>
              </div>
            )}

            {challenge.challenge_image_base64 && (
              <img
                src={`data:image/png;base64,${challenge.challenge_image_base64}`}
                alt="CAPTCHA challenge"
                style={{ maxWidth: 280, borderRadius: 8, border: '1px solid var(--border-subtle)' }}
              />
            )}

            {challenge.challenge_type === 'static_image' && (
              <input
                type="text"
                placeholder="Type the CAPTCHA answer here…"
                value={manualAnswer[challenge.id] ?? ''}
                onChange={(e) => setManualAnswer((prev) => ({ ...prev, [challenge.id]: e.target.value }))}
                className="form-input"
                style={{ fontFamily: 'monospace', fontSize: '0.875rem' }}
              />
            )}

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <button
                onClick={() => handleResolve(challenge.id)}
                disabled={resolving === challenge.id}
                className="btn-outline"
                style={{ borderColor: 'rgba(84,245,141,0.3)', color: 'var(--green-primary)', gap: 6 }}
              >
                {resolving === challenge.id ? (
                  <div className="spinner" style={{ width: 12, height: 12 }} />
                ) : (
                  <CheckCircle2 style={{ width: 13, height: 13 }} />
                )}
                Mark resolved
              </button>
              <button
                onClick={() => handleCancel(challenge.id)}
                className="btn-ghost"
                style={{ gap: 6 }}
              >
                <XCircle style={{ width: 13, height: 13 }} /> Skip
              </button>
              <span style={{ marginLeft: 'auto', fontSize: '0.7rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: 4 }}>
                <Eye style={{ width: 11, height: 11 }} />
                Solve in browser, then mark resolved
              </span>
            </div>
          </div>
        ))}
      </div>
    </motion.div>
  );
};
