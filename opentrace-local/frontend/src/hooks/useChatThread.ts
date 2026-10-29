import { useState, useCallback, useRef } from 'react';
import type { ChatMessage, ChatCard, ToolProgressItem } from '../types/chat';

let msgCounter = 0;
const uid = () => `m-${Date.now()}-${++msgCounter}`;

export function useChatThread() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const ref = useRef<ChatMessage[]>([]);

  const _sync = (msgs: ChatMessage[]) => {
    ref.current = msgs;
    setMessages([...msgs]);
  };

  const addMessage = useCallback(
    (msg: Omit<ChatMessage, 'id' | 'timestamp'>): string => {
      const full: ChatMessage = { ...msg, id: uid(), timestamp: new Date() };
      _sync([...ref.current, full]);
      return full.id;
    },
    []
  );

  const updateMessage = useCallback((id: string, patch: Partial<ChatMessage>) => {
    _sync(ref.current.map((m) => (m.id === id ? { ...m, ...patch } : m)));
  }, []);

  const removeMessage = useCallback((id: string) => {
    _sync(ref.current.filter((m) => m.id !== id));
  }, []);

  const clearThread = useCallback(() => _sync([]), []);

  /** Send user message immediately. */
  const userSay = useCallback(
    (text: string, card?: ChatCard) =>
      addMessage({ role: 'user', text, card }),
    [addMessage]
  );

  /** Send system divider. */
  const systemSay = useCallback(
    (text: string) => addMessage({ role: 'system', text }),
    [addMessage]
  );

  /**
   * Deliver an assistant message after a short simulated delay.
   * Returns the message id.
   */
  const assistantSay = useCallback(
    async (text: string, card?: ChatCard, delayMs = 280): Promise<string> => {
      setIsStreaming(true);
      await new Promise((r) => setTimeout(r, delayMs));
      setIsStreaming(false);
      return addMessage({ role: 'assistant', text, card });
    },
    [addMessage]
  );

  /**
   * Add a tool-progress card; returns an updater function so callers can
   * update individual step statuses as they complete.
   */
  const addToolProgress = useCallback(
    (items: ToolProgressItem[], convId: string) => {
      const msgId = addMessage({
        role: 'assistant',
        text: '',
        card: { type: 'tool_progress', data: { items, convId } },
      });
      const update = (newItems: ToolProgressItem[]) => {
        updateMessage(msgId, {
          card: { type: 'tool_progress', data: { items: newItems, convId } },
        });
      };
      return { msgId, update };
    },
    [addMessage, updateMessage]
  );

  return {
    messages,
    isStreaming,
    addMessage,
    updateMessage,
    removeMessage,
    clearThread,
    userSay,
    systemSay,
    assistantSay,
    addToolProgress,
    setIsStreaming,
  };
}
