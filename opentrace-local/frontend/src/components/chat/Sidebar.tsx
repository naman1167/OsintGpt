import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Zap, Plus, Search, Trash2, Edit3, MoreHorizontal, Settings, Wrench, X } from 'lucide-react';
import type { Conversation } from '../../types/chat';

interface SidebarProps {
  conversations: Conversation[];
  loading: boolean;
  activeConvId: string | null;
  onSelect: (id: string) => void;
  onNewChat: () => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
  onOpenTools: () => void;
  onOpenSettings: () => void;
}

/** Groups conversations into Today / Last 7 days / Older */
function groupConversations(convs: Conversation[]) {
  const now = Date.now();
  const DAY = 86400_000;
  const today: Conversation[] = [];
  const week: Conversation[] = [];
  const older: Conversation[] = [];

  // Filter out any conversations with no valid id to prevent duplicate-key warnings
  const valid = convs.filter((c) => c.id && c.id.trim() !== '');

  for (const c of valid) {
    const delta = now - new Date(c.updatedAt).getTime();
    if (delta < DAY) today.push(c);
    else if (delta < 7 * DAY) week.push(c);
    else older.push(c);
  }
  return { today, week, older };
}

const ConvRow: React.FC<{
  conv: Conversation;
  isActive: boolean;
  onSelect: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
}> = ({ conv, isActive, onSelect, onRename, onDelete }) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [renameValue, setRenameValue] = useState(conv.title);
  const renameRef = useRef<HTMLInputElement>(null);

  useEffect(() => { if (renaming) renameRef.current?.focus(); }, [renaming]);

  const handleRenameSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (renameValue.trim()) { onRename(renameValue.trim()); }
    setRenaming(false);
    setMenuOpen(false);
  };

  const relativeTime = (iso: string) => {
    const delta = Date.now() - new Date(iso).getTime();
    if (delta < 60_000) return 'just now';
    if (delta < 3600_000) return `${Math.floor(delta / 60_000)}m ago`;
    if (delta < 86400_000) return `${Math.floor(delta / 3600_000)}h ago`;
    return `${Math.floor(delta / 86400_000)}d ago`;
  };

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -8 }}
      transition={{ duration: 0.18 }}
      className={`sidebar-conv-row ${isActive ? 'active' : ''}`}
      onClick={() => !renaming && onSelect()}
    >
      {/* Status dot */}
      <div
        style={{
          width: 6, height: 6, borderRadius: '50%', flexShrink: 0,
          background: isActive ? 'var(--green-primary)' : conv.messageCount > 0 ? 'var(--green-dim)' : 'var(--text-muted)',
          boxShadow: isActive ? '0 0 6px var(--green-primary)' : 'none',
        }}
      />

      {/* Title / rename */}
      <div style={{ flex: 1, minWidth: 0 }}>
        {renaming ? (
          <form onSubmit={handleRenameSubmit} onClick={(e) => e.stopPropagation()}>
            <input
              ref={renameRef}
              value={renameValue}
              onChange={(e) => setRenameValue(e.target.value)}
              onBlur={handleRenameSubmit}
              onKeyDown={(e) => { if (e.key === 'Escape') { setRenaming(false); setMenuOpen(false); } }}
              className="form-input"
              style={{ padding: '4px 8px', fontSize: '0.8rem', borderRadius: 6 }}
            />
          </form>
        ) : (
          <>
            <p style={{
              fontSize: '0.8125rem', fontWeight: isActive ? 600 : 400,
              color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              margin: 0,
            }}>
              {conv.title}
            </p>
            <p style={{
              fontSize: '0.7rem', color: 'var(--text-muted)',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
              margin: '1px 0 0',
            }}>
              {relativeTime(conv.updatedAt)}
              {conv.messageCount > 0 && ` · ${conv.messageCount} items`}
            </p>
          </>
        )}
      </div>

      {/* Row actions (visible on hover/active) */}
      <div
        style={{ display: 'flex', alignItems: 'center', flexShrink: 0, opacity: 0 }}
        className="conv-row-actions"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={(e) => { e.stopPropagation(); setMenuOpen(!menuOpen); }}
          className="composer-icon-btn"
          style={{ width: 24, height: 24 }}
          aria-label="More options"
        >
          <MoreHorizontal style={{ width: 13, height: 13 }} />
        </button>
      </div>

      {/* Dropdown menu */}
      <AnimatePresence>
        {menuOpen && (
          <motion.div
            initial={{ opacity: 0, scale: 0.92, y: -4 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.92, y: -4 }}
            transition={{ duration: 0.13 }}
            style={{
              position: 'absolute', right: 8, top: 38, zIndex: 50,
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 10, boxShadow: '0 8px 24px rgba(0,0,0,0.5)',
              minWidth: 140, overflow: 'hidden',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              className="btn-ghost"
              style={{ width: '100%', justifyContent: 'flex-start', borderRadius: 0, padding: '9px 14px' }}
              onClick={() => { setRenaming(true); setMenuOpen(false); }}
            >
              <Edit3 style={{ width: 13, height: 13 }} /> Rename
            </button>
            <button
              className="btn-danger-ghost"
              style={{ width: '100%', justifyContent: 'flex-start', borderRadius: 0, padding: '9px 14px' }}
              onClick={() => { setMenuOpen(false); onDelete(); }}
            >
              <Trash2 style={{ width: 13, height: 13 }} /> Delete
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};

const GroupLabel: React.FC<{ label: string }> = ({ label }) => (
  <div style={{ padding: '16px 12px 4px', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
    {label}
  </div>
);

export const Sidebar: React.FC<SidebarProps> = ({
  conversations,
  loading,
  activeConvId,
  onSelect,
  onNewChat,
  onRename,
  onDelete,
  onOpenTools,
  onOpenSettings,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => { if (searchOpen) searchRef.current?.focus(); }, [searchOpen]);

  const filtered = conversations.filter((c) =>
    !searchQuery || c.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const groups = groupConversations(filtered);

  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className="sidebar"
    >
      {/* Brand */}
      <div style={{ padding: '18px 16px 14px', flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16 }}>
          <div
            style={{
              width: 32, height: 32, borderRadius: 10, flexShrink: 0,
              background: 'linear-gradient(135deg, var(--green-dark), var(--green-dim))',
              border: '1px solid var(--border-active)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 14px rgba(84,245,141,0.18)',
            }}
          >
            <Zap style={{ width: 16, height: 16, color: 'var(--green-primary)' }} />
          </div>
          <div>
            <p style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>OpenTrace</p>
            <p style={{ fontSize: '0.65rem', color: 'var(--text-muted)', margin: 0, fontFamily: 'monospace' }}>local evidence assistant</p>
          </div>
        </div>

        <button onClick={onNewChat} className="btn-green" style={{ width: '100%', justifyContent: 'center', padding: '9px 16px' }}>
          <Plus style={{ width: 15, height: 15 }} />
          New chat
        </button>
      </div>

      {/* Search */}
      <div style={{ padding: '0 8px 6px', flexShrink: 0 }}>
        {searchOpen ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 10px', background: 'rgba(5,8,6,0.5)', border: '1px solid var(--border-subtle)', borderRadius: 10 }}>
            <Search style={{ width: 14, height: 14, color: 'var(--text-muted)', flexShrink: 0 }} />
            <input
              ref={searchRef}
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onBlur={() => { if (!searchQuery) setSearchOpen(false); }}
              placeholder="Search chats…"
              style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: '0.8rem', color: 'var(--text-primary)' }}
              aria-label="Search conversations"
            />
            {searchQuery && (
              <button onClick={() => { setSearchQuery(''); setSearchOpen(false); }} className="composer-icon-btn" style={{ width: 20, height: 20 }}>
                <X style={{ width: 11, height: 11 }} />
              </button>
            )}
          </div>
        ) : (
          <button onClick={() => setSearchOpen(true)} className="btn-ghost" style={{ width: '100%', justifyContent: 'flex-start', fontSize: '0.8rem' }}>
            <Search style={{ width: 13, height: 13 }} /> Search chats
          </button>
        )}
      </div>

      {/* Conversation list */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '0 8px' }}>
        {loading ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: '8px 4px' }}>
            {[...Array(4)].map((_, i) => (
              <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 4, padding: '10px 8px' }}>
                <div className="skeleton" style={{ height: 12, width: '75%', borderRadius: 6 }} />
                <div className="skeleton" style={{ height: 10, width: '45%', borderRadius: 6 }} />
              </div>
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '32px 16px' }}>
            <Zap style={{ width: 28, height: 28, color: 'var(--text-muted)', margin: '0 auto 8px' }} />
            <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
              {searchQuery ? 'No matching chats' : 'No chats yet'}
            </p>
            {!searchQuery && (
              <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4 }}>
                Send a message to start
              </p>
            )}
          </div>
        ) : (
          <AnimatePresence>
            {groups.today.length > 0 && (
              <>
                <GroupLabel label="Today" />
                {groups.today.map((c, i) => (
                  <ConvRow
                    key={c.id || `today-${i}`}
                    conv={c}
                    isActive={c.id === activeConvId}
                    onSelect={() => onSelect(c.id)}
                    onRename={(t) => onRename(c.id, t)}
                    onDelete={() => onDelete(c.id)}
                  />
                ))}
              </>
            )}
            {groups.week.length > 0 && (
              <>
                <GroupLabel label="Previous 7 days" />
                {groups.week.map((c, i) => (
                  <ConvRow
                    key={c.id || `week-${i}`}
                    conv={c}
                    isActive={c.id === activeConvId}
                    onSelect={() => onSelect(c.id)}
                    onRename={(t) => onRename(c.id, t)}
                    onDelete={() => onDelete(c.id)}
                  />
                ))}
              </>
            )}
            {groups.older.length > 0 && (
              <>
                <GroupLabel label="Older" />
                {groups.older.map((c, i) => (
                  <ConvRow
                    key={c.id || `older-${i}`}
                    conv={c}
                    isActive={c.id === activeConvId}
                    onSelect={() => onSelect(c.id)}
                    onRename={(t) => onRename(c.id, t)}
                    onDelete={() => onDelete(c.id)}
                  />
                ))}
              </>
            )}
          </AnimatePresence>
        )}
      </div>

      {/* Footer */}
      <div style={{ padding: '10px 8px', borderTop: '1px solid var(--border-dim)', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 2 }}>
        <button onClick={onOpenTools} className="btn-ghost" style={{ width: '100%', justifyContent: 'flex-start', fontSize: '0.8rem' }}>
          <Wrench style={{ width: 13, height: 13 }} /> Tools
        </button>
        <button onClick={onOpenSettings} className="btn-ghost" style={{ width: '100%', justifyContent: 'flex-start', fontSize: '0.8rem' }}>
          <Settings style={{ width: 13, height: 13 }} /> Settings
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '6px 10px', marginTop: 2 }}>
          <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--green-primary)', boxShadow: '0 0 5px var(--green-primary)' }} />
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'monospace' }}>local · 127.0.0.1</span>
        </div>
      </div>
    </motion.div>
  );
};
