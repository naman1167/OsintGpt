import { useState, useEffect, useCallback } from 'react';
import type { Conversation } from '../types/chat';
import { apiClient } from '../api/client';

/** Maps investigations to Conversation objects for the sidebar. */
export function useConversations() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const invs = await apiClient.listConversations();
      const convs: Conversation[] = invs.map((inv) => ({
        id: inv.id,
        title: inv.name,
        preview: inv.notes || '',
        status: inv.status === 'archived' ? 'archived' : 'active',
        messageCount: (inv.indicators_count ?? 0) + (inv.findings_count ?? 0),
        createdAt: inv.created_at,
        updatedAt: inv.updated_at,
      }));
      setConversations(convs);
    } catch (err) {
      console.error('[useConversations] load error:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 20_000);
    return () => clearInterval(interval);
  }, [load]);

  const addConversation = useCallback((conv: Conversation) => {
    setConversations((prev) => [conv, ...prev]);
  }, []);

  const renameConversation = useCallback(async (id: string, title: string) => {
    try {
      await apiClient.renameConversation(id, title);
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title } : c))
      );
    } catch (err) {
      console.error('[useConversations] rename error:', err);
    }
  }, []);

  const deleteConversation = useCallback(async (id: string) => {
    try {
      await apiClient.deleteInvestigation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      console.error('[useConversations] delete error:', err);
    }
  }, []);

  return {
    conversations,
    loading,
    refresh: load,
    addConversation,
    renameConversation,
    deleteConversation,
  };
}
