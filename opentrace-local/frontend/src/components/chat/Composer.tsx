import React, { useState, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Paperclip, Mic, Send, Square, X, Image as ImageIcon, FileText } from 'lucide-react';
import type { AttachedFile } from '../../types/chat';

interface ComposerProps {
  value: string;
  onChange: (v: string) => void;
  onSubmit: (text: string, files: AttachedFile[]) => void;
  isStreaming?: boolean;
  onStop?: () => void;
  placeholder?: string;
}

export const Composer: React.FC<ComposerProps> = ({
  value,
  onChange,
  onSubmit,
  isStreaming = false,
  onStop,
  placeholder = 'Paste a username, URL, image, screenshot, or what you know…',
}) => {
  const [attachments, setAttachments] = useState<AttachedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  let idCounter = useRef(0);

  const makeId = () => `f-${Date.now()}-${++idCounter.current}`;

  const addFiles = useCallback(async (files: FileList | File[]) => {
    const arr = Array.from(files);
    const newAttachments: AttachedFile[] = await Promise.all(
      arr.map((file) =>
        new Promise<AttachedFile>((resolve) => {
          const id = makeId();
          if (file.type.startsWith('image/')) {
            const reader = new FileReader();
            reader.onload = (e) =>
              resolve({ id, name: file.name, size: file.size, type: file.type, dataUrl: e.target?.result as string, file });
            reader.readAsDataURL(file);
          } else {
            resolve({ id, name: file.name, size: file.size, type: file.type, file });
          }
        })
      )
    );
    setAttachments((prev) => [...prev, ...newAttachments]);
  }, []);

  const removeAttachment = (id: string) =>
    setAttachments((prev) => prev.filter((a) => a.id !== id));

  const autoResize = (el: HTMLTextAreaElement) => {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSend = () => {
    if (isStreaming) { onStop?.(); return; }
    const trimmed = value.trim();
    if (!trimmed && attachments.length === 0) return;
    onSubmit(trimmed, attachments);
    onChange('');
    setAttachments([]);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  /* ── Drag & drop ── */
  const handleDragOver = (e: React.DragEvent) => { e.preventDefault(); setIsDragging(true); };
  const handleDragLeave = () => setIsDragging(false);
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  };

  /* ── Paste image ── */
  const handlePaste = (e: React.ClipboardEvent) => {
    const items = Array.from(e.clipboardData.items);
    const imageItems = items.filter((item) => item.type.startsWith('image/'));
    if (imageItems.length) {
      e.preventDefault();
      const files = imageItems.map((item) => item.getAsFile()).filter(Boolean) as File[];
      if (files.length) addFiles(files);
    }
  };

  const hasContent = value.trim() || attachments.length > 0;
  const fileLabel = (f: AttachedFile) => {
    if (f.size > 1024 * 1024) return `${(f.size / (1024 * 1024)).toFixed(1)} MB`;
    return `${Math.round(f.size / 1024)} KB`;
  };

  return (
    <div className="composer-shell">
      <div className="composer-inner">
        <div
          className="composer-box"
          style={{ borderColor: isDragging ? 'var(--border-active)' : undefined }}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          {/* Attachments */}
          <AnimatePresence>
            {attachments.length > 0 && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="composer-attachments"
              >
                {attachments.map((att) => (
                  <motion.div
                    key={att.id}
                    initial={{ opacity: 0, scale: 0.85 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.85 }}
                    transition={{ duration: 0.15 }}
                    className="attach-chip"
                  >
                    {att.type.startsWith('image/') ? (
                      att.dataUrl ? (
                        <img src={att.dataUrl} alt={att.name} style={{ width: 18, height: 18, borderRadius: 3, objectFit: 'cover' }} />
                      ) : (
                        <ImageIcon style={{ width: 14, height: 14 }} />
                      )
                    ) : (
                      <FileText style={{ width: 14, height: 14 }} />
                    )}
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {att.name}
                    </span>
                    <span style={{ color: 'var(--text-muted)', flexShrink: 0, fontSize: '0.65rem' }}>
                      {fileLabel(att)}
                    </span>
                    <button
                      onClick={() => removeAttachment(att.id)}
                      className="attach-chip-remove"
                      title="Remove attachment"
                    >
                      <X style={{ width: 9, height: 9 }} />
                    </button>
                  </motion.div>
                ))}
              </motion.div>
            )}
          </AnimatePresence>

          {/* Textarea */}
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => { onChange(e.target.value); autoResize(e.target); }}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            placeholder={placeholder}
            rows={1}
            className="composer-textarea"
            aria-label="Message input"
          />

          {/* Toolbar */}
          <div className="composer-toolbar">
            <div className="composer-actions-left">
              <button
                onClick={() => fileInputRef.current?.click()}
                className="composer-icon-btn"
                title="Attach file or image"
                aria-label="Attach file"
              >
                <Paperclip style={{ width: 17, height: 17 }} />
              </button>
              <button
                className="composer-icon-btn"
                title="Voice input (coming soon)"
                aria-label="Voice input"
                disabled
                style={{ opacity: 0.35 }}
              >
                <Mic style={{ width: 17, height: 17 }} />
              </button>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="image/*,.pdf,.txt,.csv,.json,.zip"
                style={{ display: 'none' }}
                onChange={(e) => { if (e.target.files) addFiles(e.target.files); e.target.value = ''; }}
              />
            </div>

            <div className="composer-actions-right">
              {/* Drag hint */}
              {isDragging && (
                <span style={{ fontSize: '0.75rem', color: 'var(--green-primary)', marginRight: 4 }}>
                  Drop to attach
                </span>
              )}

              {/* Send / Stop */}
              {isStreaming ? (
                <motion.button
                  whileTap={{ scale: 0.92 }}
                  onClick={onStop}
                  className="stop-btn"
                  title="Stop"
                  aria-label="Stop generation"
                >
                  <Square style={{ width: 14, height: 14 }} />
                </motion.button>
              ) : (
                <motion.button
                  whileTap={{ scale: 0.9, rotate: -15 }}
                  onClick={handleSend}
                  disabled={!hasContent}
                  className="send-btn"
                  title="Send (Enter)"
                  aria-label="Send message"
                >
                  <Send style={{ width: 15, height: 15 }} />
                </motion.button>
              )}
            </div>
          </div>
        </div>

        {/* Footer */}
        <p style={{ textAlign: 'center', fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: 6 }}>
          Public-source only · local · identity_claim=false · <kbd style={{ fontFamily: 'monospace', background: 'rgba(84,245,141,0.06)', padding: '1px 4px', borderRadius: 3, border: '1px solid var(--border-dim)' }}>Enter</kbd> to send · <kbd style={{ fontFamily: 'monospace', background: 'rgba(84,245,141,0.06)', padding: '1px 4px', borderRadius: 3, border: '1px solid var(--border-dim)' }}>Shift+Enter</kbd> for newline
        </p>
      </div>
    </div>
  );
};
