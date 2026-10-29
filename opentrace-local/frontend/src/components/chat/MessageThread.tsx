import React, { useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Zap } from 'lucide-react';
import type { ChatMessage } from '../../types/chat';
import type { ToolProgressCardData, ScanPlanCardData, FindingsCardData, ChallengeCardData, ApprovalCardData } from '../../types/chat';

import { ToolProgressCard } from './cards/ToolProgressCard';
import { ScanPlanCard } from './cards/ScanPlanCard';
import { FindingsCard } from './cards/FindingsCard';
import { ChallengeCard } from './cards/ChallengeCard';
import { ApprovalCard } from './cards/ApprovalCard';

interface MessageThreadProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  onRefresh: () => void;
  onApprovalComplete: () => void;
}

const AssistantAvatar: React.FC = () => (
  <div className="msg-assistant-avatar" aria-hidden="true">
    <Zap style={{ width: 14, height: 14, color: 'var(--green-primary)' }} />
  </div>
);

const USER_VARIANTS = {
  initial: { opacity: 0, x: 8, y: 4 },
  animate: { opacity: 1, x: 0, y: 0 },
};
const ASSISTANT_VARIANTS = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
};

const MessageRow: React.FC<{
  message: ChatMessage;
  onRefresh: () => void;
  onApprovalComplete: () => void;
}> = ({ message, onRefresh, onApprovalComplete }) => {
  const { role, text, card, timestamp } = message;

  if (role === 'system') {
    return (
      <div className="message-wrapper">
        <div className="msg-system">
          <span className="msg-system-text">{text}</span>
        </div>
      </div>
    );
  }

  if (role === 'user') {
    return (
      <motion.div
        variants={USER_VARIANTS}
        initial="initial"
        animate="animate"
        transition={{ duration: 0.2, ease: 'easeOut' }}
        className="message-wrapper"
      >
        <div className="msg-user">
          <div className="msg-user-bubble">
            <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{text}</p>
          </div>
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 2 }}>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
            {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        </div>
      </motion.div>
    );
  }

  // Assistant
  return (
    <motion.div
      variants={ASSISTANT_VARIANTS}
      initial="initial"
      animate="animate"
      transition={{ duration: 0.22, ease: 'easeOut' }}
      className="message-wrapper"
    >
      <div className="msg-assistant">
        <AssistantAvatar />
        <div className="msg-assistant-content">
          {text && (
            <p style={{ margin: 0, whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>{text}</p>
          )}

          {/* Inline cards */}
          {card && (
            <div style={{ marginTop: text ? 10 : 0 }}>
              {card.type === 'tool_progress' && (
                <ToolProgressCard data={card.data as ToolProgressCardData} />
              )}
              {card.type === 'scan_plan' && (
                <ScanPlanCard data={card.data as ScanPlanCardData} onScanComplete={onRefresh} />
              )}
              {card.type === 'approval_gate' && (
                <ApprovalCard
                  data={card.data as ApprovalCardData}
                  onComplete={onApprovalComplete}
                  onCancel={onRefresh}
                />
              )}
              {card.type === 'findings_grid' && (
                <FindingsCard data={card.data as FindingsCardData} />
              )}
              {card.type === 'challenge_alert' && (
                <ChallengeCard data={card.data as ChallengeCardData} onResolved={onRefresh} />
              )}
            </div>
          )}

          {!card && timestamp && (
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: 4, display: 'block' }}>
              {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
            </span>
          )}
        </div>
      </div>
    </motion.div>
  );
};

export const MessageThread: React.FC<MessageThreadProps> = ({
  messages,
  isStreaming,
  onRefresh,
  onApprovalComplete,
}) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isStreaming]);

  return (
    <div className="chat-messages" role="log" aria-live="polite" aria-label="Conversation">
      <AnimatePresence initial={false}>
        {messages.map((msg) => (
          <MessageRow
            key={msg.id}
            message={msg}
            onRefresh={onRefresh}
            onApprovalComplete={onApprovalComplete}
          />
        ))}
      </AnimatePresence>

      {/* Typing indicator */}
      <AnimatePresence>
        {isStreaming && (
          <motion.div
            key="typing"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 6 }}
            transition={{ duration: 0.18 }}
            className="message-wrapper"
          >
            <div className="msg-assistant">
              <AssistantAvatar />
              <div className="msg-assistant-content">
                <div className="typing-dots">
                  <div className="typing-dot" />
                  <div className="typing-dot" />
                  <div className="typing-dot" />
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div ref={bottomRef} style={{ height: 1 }} />
    </div>
  );
};
