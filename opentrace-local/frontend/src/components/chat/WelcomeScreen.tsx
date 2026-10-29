import React from 'react';
import { motion } from 'framer-motion';
import { Zap, User, Link2, Image, Phone, Wallet, FileText } from 'lucide-react';

interface WelcomeScreenProps {
  onSuggestion: (text: string) => void;
}

const SUGGESTIONS = [
  { icon: User,     label: 'Check a username',           fill: 'Check username: ' },
  { icon: Image,    label: 'Analyze a screenshot',       fill: 'Analyze this screenshot: ' },
  { icon: Link2,    label: 'Check a suspicious URL',     fill: 'Check this URL: ' },
  { icon: Image,    label: 'Look at image metadata',     fill: 'Extract metadata from: ' },
  { icon: Wallet,   label: 'Trace a public wallet',      fill: 'Trace wallet: ' },
  { icon: FileText, label: 'Summarize uploaded evidence',fill: 'Summarize the evidence I upload' },
];

export const WelcomeScreen: React.FC<WelcomeScreenProps> = ({ onSuggestion }) => (
  <div
    style={{
      flex: 1, display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      padding: '48px 24px', gap: 32,
    }}
  >
    {/* Logo */}
    <motion.div
      initial={{ opacity: 0, scale: 0.85 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.35, ease: 'easeOut' }}
      style={{ textAlign: 'center' }}
    >
      <div
        style={{
          width: 56, height: 56, borderRadius: 16,
          background: 'linear-gradient(135deg, var(--green-dark), var(--green-dim))',
          border: '1px solid var(--border-active)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          margin: '0 auto 16px',
          boxShadow: '0 0 32px rgba(84,245,141,0.2), 0 0 64px rgba(39,185,99,0.08)',
          animation: 'logoFloat 3s ease-in-out infinite',
        }}
      >
        <Zap style={{ width: 28, height: 28, color: 'var(--green-primary)' }} />
      </div>
      <h1 style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: 6 }}>
        OpenTrace
      </h1>
      <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', maxWidth: 360, lineHeight: 1.6 }}>
        Local evidence assistant · all analysis stays on{' '}
        <span style={{ fontFamily: 'monospace', color: 'var(--green-muted)' }}>127.0.0.1</span>
      </p>
    </motion.div>

    {/* Assistant greeting */}
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.15, duration: 0.3 }}
      style={{
        maxWidth: 520,
        padding: '18px 22px',
        background: 'var(--bg-card)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 16,
        backdropFilter: 'blur(12px)',
        textAlign: 'center',
      }}
    >
      <p style={{ fontSize: '1rem', color: 'var(--text-primary)', lineHeight: 1.65 }}>
        Hey — drop a <strong style={{ color: 'var(--green-primary)' }}>username</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>link</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>screenshot</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>image</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>email</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>phone</strong>,{' '}
        <strong style={{ color: 'var(--green-primary)' }}>wallet</strong>, or any public clue.
        <br />
        I'll organize the evidence and run the relevant available checks.
      </p>
    </motion.div>

    {/* Suggestion pills */}
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.28, duration: 0.3 }}
      style={{
        display: 'flex', flexWrap: 'wrap', gap: 8,
        justifyContent: 'center', maxWidth: 560,
      }}
    >
      {SUGGESTIONS.map(({ icon: Icon, label, fill }, i) => (
        <motion.button
          key={label}
          initial={{ opacity: 0, scale: 0.92 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.32 + i * 0.05, duration: 0.2 }}
          onClick={() => onSuggestion(fill)}
          className="suggestion-pill"
        >
          <Icon style={{ width: 14, height: 14 }} />
          {label}
        </motion.button>
      ))}
    </motion.div>

    {/* Privacy note */}
    <motion.p
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay: 0.6, duration: 0.4 }}
      style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textAlign: 'center' }}
    >
      Public sources only · no identity claims made · all data retained locally
    </motion.p>
  </div>
);
