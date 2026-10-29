import React, { useState, useCallback, useEffect, useRef } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { BarChart2, Download, Wrench, Settings, X } from 'lucide-react';

import { Sidebar } from './Sidebar';
import { MessageThread } from './MessageThread';
import { Composer } from './Composer';
import { WelcomeScreen } from './WelcomeScreen';
import { DetailDrawer } from './drawer/DetailDrawer';

import { useChatThread } from '../../hooks/useChatThread';
import { useConversations } from '../../hooks/useConversations';
import { apiClient } from '../../api/client';

import type { AttachedFile, DrawerState, DrawerTab, Conversation } from '../../types/chat';
import type { Finding, Indicator, ScanPlan, Challenge, CorrelationGraph, ScanMode } from '../../types';

// ── Indicator detection heuristics ────────────────────────────────────────────
function detectIndicator(text: string): string | null {
  const t = text.trim();
  // URL
  if (/^https?:\/\//i.test(t)) return t;
  // Email
  if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(t)) return t;
  // Phone (loose)
  if (/^\+?[\d\s\-\(\)]{8,16}$/.test(t)) return t;
  // @handle or bare handle (2-32 chars)
  if (/^@?[a-zA-Z0-9_\.]{2,32}$/.test(t)) return t;
  // Crypto wallet (rough)
  if (/^(0x[a-fA-F0-9]{40}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-z0-9]{6,87})$/.test(t)) return t;
  // Domain
  if (/^[a-z0-9]+([\-.]{1}[a-z0-9]+)*\.[a-z]{2,}$/i.test(t)) return t;
  return null;
}

const DEFAULT_SCAN_MODE: ScanMode = 'Local-tools scan';

export const ChatShell: React.FC = () => {
  // Conversations (sidebar)
  const { conversations, loading: convsLoading, refresh: refreshConvs, addConversation, renameConversation, deleteConversation } = useConversations();

  // Active conversation state
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [indicators, setIndicators] = useState<Indicator[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [challenges, setChallenges] = useState<Challenge[]>([]);
  const [graph, setGraph] = useState<CorrelationGraph | null>(null);
  const [scanPlan, setScanPlan] = useState<ScanPlan | null>(null);

  // UI
  const [composerValue, setComposerValue] = useState('');
  const [drawer, setDrawer] = useState<DrawerState>({ open: false, tab: 'sources', convId: '' });

  // Chat thread
  const { messages, isStreaming, setIsStreaming, userSay, systemSay, assistantSay, addToolProgress, clearThread } = useChatThread();

  const pendingChallengesCount = useRef(0);

  // ── Load / refresh conversation data ──────────────────────────────────────
  const refreshConvData = useCallback(async (convId: string) => {
    try {
      const [inds, finds, chs, gr] = await Promise.all([
        apiClient.getIndicators(convId),
        apiClient.getFindings(convId),
        apiClient.getChallenges(convId),
        apiClient.getGraph(convId),
      ]);
      setIndicators(inds);
      setFindings(finds);
      setChallenges(chs);
      setGraph(gr);

      const pc = (chs as Challenge[]).filter((c) => c.status === 'awaiting_human_verification').length;

      // Poll for newly appeared challenges
      if (pc > pendingChallengesCount.current) {
        const newOnes = (chs as Challenge[]).filter((c: Challenge) => c.status === 'awaiting_human_verification');
        await assistantSay(
          `A source requires manual verification.`,
          { type: 'challenge_alert', data: { challenges: newOnes, convId } }
        );
      }
      pendingChallengesCount.current = pc;

      return { inds, finds, chs, gr };
    } catch (err) {
      console.error('[ChatShell] refreshConvData error:', err);
      return null;
    }
  }, [assistantSay]);

  // ── Select existing conversation ──────────────────────────────────────────
  const selectConversation = useCallback(async (convId: string) => {
    if (convId === activeConvId) return;
    setActiveConvId(convId);
    clearThread();
    setDrawer((d) => ({ ...d, convId, open: d.open }));
    pendingChallengesCount.current = 0;

    systemSay('Loading conversation…');
    const result = await refreshConvData(convId);
    if (!result) return;
    const { finds } = result;

    // Show summary
    await assistantSay(
      finds.length > 0
        ? `Conversation loaded. ${finds.filter(f => f.status === 'success').length} result${finds.filter(f => f.status === 'success').length !== 1 ? 's' : ''} available — type anything or view results.`
        : `Conversation loaded. Type a clue or message to continue.`
    );
  }, [activeConvId, clearThread, systemSay, assistantSay, refreshConvData]);

  // ── Poll for challenge updates while a conversation is active ─────────────
  useEffect(() => {
    if (!activeConvId) return;
    const interval = setInterval(() => refreshConvData(activeConvId), 15_000);
    return () => clearInterval(interval);
  }, [activeConvId, refreshConvData]);

  // ── Update drawer with live data ──────────────────────────────────────────
  useEffect(() => {
    if (drawer.open && activeConvId) {
      setDrawer((d) => ({
        ...d,
        convId: activeConvId,
        findings,
        indicators,
        graph: graph ?? undefined,
      }));
    }
  }, [findings, indicators, graph, activeConvId, drawer.open]);

  // ── Run scan after approval or for offline mode ───────────────────────────
  const executeScanAfterApproval = useCallback(async (convId: string, plan: ScanPlan) => {
    setIsStreaming(true);
    const progressItems = plan.steps.map((s) => ({
      id: s.id,
      label: s.name,
      status: 'running' as const,
      detail: s.indicator_type,
    }));
    const { update: updateProgress } = addToolProgress(progressItems, convId);

    try {
      const results = await apiClient.executeScan(convId, {
        scan_mode: plan.scan_mode,
        approved_step_ids: plan.steps.map((s) => s.id),
        confirmed_lawful_authorization: true,
      });
      // Map tool progress based on step configuration and returned finding status
      const statusMap = new Map<string, 'done' | 'skipped' | 'error'>();
      for (const f of results) {
        if (f.status === 'success' || f.status === 'empty') {
          statusMap.set(f.provider, 'done');
        } else if (f.status === 'not_configured' || f.status === 'disabled') {
          statusMap.set(f.provider, 'skipped');
        } else if (f.status === 'error') {
          statusMap.set(f.provider, 'error');
        }
      }

      updateProgress(
        progressItems.map((p) => {
          const step = plan.steps.find((s) => s.id === p.id);
          const toolId = step?.tool_or_provider_id || '';
          let status: 'done' | 'skipped' | 'error' = 'done';

          if (step && !step.is_key_configured) {
            status = 'skipped';
          } else if (statusMap.has(toolId)) {
            status = statusMap.get(toolId)!;
          }
          return { ...p, status };
        })
      );

      setFindings(results);
      const successfulCount = results.filter((f) => f.status === 'success').length;
      await assistantSay(
        successfulCount > 0
          ? `Found ${successfulCount} result${successfulCount !== 1 ? 's' : ''} from public sources.`
          : 'Checks completed — no public results found for these indicators.',
        {
          type: 'findings_grid',
          data: { findings: results, convId },
        }
      );
    } catch (err) {
      console.error('[ChatShell] scan execution error:', err);
      updateProgress(progressItems.map((p) => ({ ...p, status: 'error' as const })));
      await assistantSay('Some checks failed. Review the tool status in the details panel.');
    } finally {
      setIsStreaming(false);
      await refreshConvData(convId);
    }
  }, [addToolProgress, assistantSay, refreshConvData, setIsStreaming]);

  // ── Main submit handler ───────────────────────────────────────────────────
  const handleSubmit = useCallback(async (text: string, files: AttachedFile[]) => {
    const hasText = text.trim().length > 0;
    const hasFiles = files.length > 0;
    if (!hasText && !hasFiles) return;

    // 1. Show user message
    userSay(text || `[${files.map((f) => f.name).join(', ')}]`);

    let convId = activeConvId;

    // 2. Auto-create conversation if first message
    if (!convId) {
      try {
        setIsStreaming(true);
        const inv = await apiClient.createConversation(text || files[0].name);
        convId = inv.id;
        setActiveConvId(convId);
        pendingChallengesCount.current = 0;

        // Add to sidebar immediately
        const newConv: Conversation = {
          id: inv.id,
          title: inv.name,
          preview: text.slice(0, 60),
          status: 'active',
          messageCount: 0,
          createdAt: inv.created_at,
          updatedAt: inv.updated_at,
        };
        addConversation(newConv);
        setDrawer((d) => ({ ...d, convId: inv.id }));
      } catch (err) {
        await assistantSay('Failed to start conversation — is the backend running?');
        setIsStreaming(false);
        return;
      }
    }

    // 3. Send message to AI for smart indicator extraction & response
    try {
      setIsStreaming(true);
      const history = messages.slice(-6).map((m) => ({
        role: m.role,
        content: m.text,
      }));

      const chatRes = await apiClient.sendChatMessage(convId, text, history, DEFAULT_SCAN_MODE);

      // Show AI conversational reply
      await assistantSay(chatRes.reply);

      // Update extracted indicators state
      if (chatRes.extracted_indicators && chatRes.extracted_indicators.length > 0) {
        setIndicators(chatRes.extracted_indicators);
      }

      // Check if we have a scan plan
      const plan = chatRes.scan_plan;
      setScanPlan(plan);

      if (!plan || plan.total_steps === 0) {
        setIsStreaming(false);
        refreshConvs();
        return;
      }

      // 4. Local-tools scan: run automatically / silently
      if (plan.scan_mode === 'Offline evidence analysis' || plan.scan_mode === 'Local-tools scan') {
        await executeScanAfterApproval(convId, plan);
      } else {
        // External APIs: show approval gate
        setIsStreaming(false);
        await assistantSay(
          `This check requires outbound API calls. Review and approve the ${plan.total_steps} proposed steps:`,
          { type: 'approval_gate', data: { plan, convId, scanMode: plan.scan_mode } }
        );
      }
    } catch (err) {
      console.error('[ChatShell] chat error:', err);
      await assistantSay('Error processing query. Please check your connection or try again.');
      setIsStreaming(false);
    } finally {
      refreshConvs();
    }
  }, [
    activeConvId, addConversation, assistantSay, executeScanAfterApproval,
    messages, refreshConvs, setIsStreaming, userSay,
  ]);

  // ── Suggestion pill handler ────────────────────────────────────────────────
  const handleSuggestion = useCallback((prefix: string) => {
    setComposerValue(prefix);
  }, []);

  // ── Drawer helpers ─────────────────────────────────────────────────────────
  const openDrawer = useCallback((tab: DrawerTab) => {
    setDrawer((d) => ({
      ...d,
      open: true,
      tab,
      convId: activeConvId ?? '',
      findings,
      indicators,
      graph: graph ?? undefined,
    }));
  }, [activeConvId, findings, indicators, graph]);

  const closeDrawer = useCallback(() => setDrawer((d) => ({ ...d, open: false })), []);
  const changeDrawerTab = useCallback((tab: DrawerTab) => setDrawer((d) => ({ ...d, tab })), []);

  const showMessages = messages.length > 0;

  return (
    <div className={`app-shell${drawer.open ? ' drawer-open' : ''}`}>
      {/* Sidebar */}
      <Sidebar
        conversations={conversations}
        loading={convsLoading}
        activeConvId={activeConvId}
        onSelect={selectConversation}
        onNewChat={() => {
          setActiveConvId(null);
          clearThread();
          setIndicators([]);
          setFindings([]);
          setChallenges([]);
          setGraph(null);
          setScanPlan(null);
          pendingChallengesCount.current = 0;
        }}
        onRename={renameConversation}
        onDelete={deleteConversation}
        onOpenTools={() => openDrawer('tools')}
        onOpenSettings={() => openDrawer('retention')}
      />

      {/* Main chat */}
      <div className="chat-main">
        {/* Top bar (only when a conversation is active) */}
        {activeConvId && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2 }}
            style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
              padding: '0 20px',
              height: 52,
              borderBottom: '1px solid var(--border-dim)',
              background: 'rgba(7,16,10,0.7)',
              backdropFilter: 'blur(16px)',
              flexShrink: 0,
              position: 'relative',
              zIndex: 5,
            }}
          >
            {/* Title */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
              <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--green-primary)', boxShadow: '0 0 5px var(--green-primary)', flexShrink: 0 }} />
              <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {conversations.find((c) => c.id === activeConvId)?.title ?? 'Chat'}
              </span>
              {isStreaming && (
                <div className="spinner" style={{ width: 12, height: 12 }} />
              )}
            </div>

            {/* Right actions */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 4, flexShrink: 0 }}>
              <button
                onClick={() => openDrawer('graph')}
                className={`btn-ghost ${drawer.open && drawer.tab === 'graph' ? 'active' : ''}`}
                style={{ fontSize: '0.8rem', gap: 5 }}
                title="Evidence graph"
                aria-label="Open graph"
              >
                <BarChart2 style={{ width: 14, height: 14 }} /> Graph
              </button>
              <button
                onClick={() => openDrawer('export')}
                className="btn-ghost"
                style={{ fontSize: '0.8rem', gap: 5 }}
                title="Export evidence"
                aria-label="Export"
              >
                <Download style={{ width: 14, height: 14 }} /> Export
              </button>
              <button
                onClick={() => openDrawer('tools')}
                className="btn-ghost"
                style={{ fontSize: '0.8rem', gap: 5 }}
                title="Tool status"
                aria-label="Tools"
              >
                <Wrench style={{ width: 14, height: 14 }} /> Tools
              </button>
              {drawer.open && (
                <button onClick={closeDrawer} className="btn-ghost" style={{ marginLeft: 4 }} aria-label="Close panel">
                  <X style={{ width: 14, height: 14 }} />
                </button>
              )}
            </div>
          </motion.div>
        )}

        {/* Message thread or Welcome screen */}
        {showMessages ? (
          <MessageThread
            messages={messages}
            isStreaming={isStreaming}
            onRefresh={() => activeConvId && refreshConvData(activeConvId)}
            onApprovalComplete={async () => {
              if (activeConvId) {
                await refreshConvData(activeConvId);
                const latest = await apiClient.getFindings(activeConvId);
                setFindings(latest);
                await assistantSay(
                  latest.filter(f => f.status === 'success').length > 0
                    ? `Scan complete. ${latest.filter(f => f.status === 'success').length} result${latest.filter(f => f.status === 'success').length !== 1 ? 's' : ''} recorded.`
                    : 'Scan complete — no public results found.',
                  {
                    type: 'findings_grid',
                    data: { findings: latest, convId: activeConvId },
                  }
                );
              }
            }}
          />
        ) : (
          <WelcomeScreen onSuggestion={handleSuggestion} />
        )}

        {/* Composer — ALWAYS enabled */}
        <Composer
          value={composerValue}
          onChange={setComposerValue}
          onSubmit={handleSubmit}
          isStreaming={isStreaming}
          onStop={() => setIsStreaming(false)}
        />
      </div>

      {/* Right detail drawer */}
      <AnimatePresence>
        {drawer.open && activeConvId && (
          <DetailDrawer
            state={{ ...drawer, convId: activeConvId }}
            onClose={closeDrawer}
            onTabChange={changeDrawerTab}
          />
        )}
      </AnimatePresence>
    </div>
  );
};
