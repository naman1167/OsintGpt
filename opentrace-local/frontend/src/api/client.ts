import axios from 'axios';
import type {
  Investigation,
  Indicator,
  Finding,
  ProviderMetadata,
  ScanPlan,
  ScanMode,
  CorrelationGraph,
} from '../types';

const api = axios.create({
  baseURL: '/api',
  timeout: 120000, // 2 minutes for multi-tool OSINT scans (Sherlock, Maigret, etc.)
  headers: { 'Content-Type': 'application/json' },
});

export const apiClient = {
  // ── Investigations (internal — used as conversation backing store) ──────
  getInvestigations: async () => {
    const res = await api.get<Investigation[]>('/investigations');
    return res.data;
  },
  getInvestigation: async (id: string) => {
    const res = await api.get<Investigation>(`/investigations/${id}`);
    return res.data;
  },
  createInvestigation: async (data: {
    name: string;
    purpose: string;
    authorization_acknowledged: boolean;
    initial_indicators?: Array<{ type: string; raw_value: string; notes?: string }>;
  }) => {
    const res = await api.post<Investigation>('/investigations', data);
    return res.data;
  },
  updateInvestigation: async (id: string, data: { name?: string; notes?: string; status?: string }) => {
    const res = await api.patch<Investigation>(`/investigations/${id}`, data);
    return res.data;
  },
  deleteInvestigation: async (id: string) => {
    const res = await api.delete(`/investigations/${id}`);
    return res.data;
  },

  // ── Indicators ──────────────────────────────────────────────────────────
  getIndicators: async (convId: string) => {
    const res = await api.get<Indicator[]>(`/investigations/${convId}/indicators`);
    return res.data;
  },
  addIndicator: async (convId: string, data: { type?: string; raw_value: string; notes?: string }) => {
    const res = await api.post<Indicator>(`/investigations/${convId}/indicators`, data);
    return res.data;
  },
  deleteIndicator: async (convId: string, indicatorId: string) => {
    const res = await api.delete(`/investigations/${convId}/indicators/${indicatorId}`);
    return res.data;
  },

  // ── Scans ───────────────────────────────────────────────────────────────
  getScanPlan: async (convId: string, scanMode: ScanMode) => {
    const res = await api.get<ScanPlan>(
      `/investigations/${convId}/scans/plan?scan_mode=${encodeURIComponent(scanMode)}`
    );
    return res.data;
  },
  executeScan: async (
    convId: string,
    data: {
      scan_mode: ScanMode;
      approved_step_ids: string[];
      confirmed_lawful_authorization: boolean;
      investigation_id?: string;
    }
  ) => {
    const payload = { investigation_id: convId, ...data };
    const res = await api.post<Finding[]>(`/investigations/${convId}/scans/execute`, payload);
    return res.data;
  },
  getFindings: async (convId: string) => {
    const res = await api.get<Finding[]>(`/investigations/${convId}/scans/findings`);
    return res.data;
  },
  getGraph: async (convId: string) => {
    const res = await api.get<CorrelationGraph>(`/investigations/${convId}/scans/graph`);
    return res.data;
  },

  // ── Providers ───────────────────────────────────────────────────────────
  getProviders: async () => {
    const res = await api.get<ProviderMetadata[]>('/providers');
    return res.data;
  },

  // ── Reports / Export ────────────────────────────────────────────────────
  getScamEvidencePack: async (convId: string) => {
    const res = await api.get(`/investigations/${convId}/reports/scam-pack`);
    return res.data;
  },
  getJsonExportUrl: (convId: string) => `/api/investigations/${convId}/reports/json`,
  getHtmlReportUrl: (convId: string) => `/api/investigations/${convId}/reports/html`,

  // ── Challenges (CAPTCHA) ─────────────────────────────────────────────────
  getChallenges: async (convId: string) => {
    const res = await api.get(`/investigations/${convId}/challenges`);
    return res.data;
  },
  openChallengeSession: async (convId: string, challengeId: string) => {
    const res = await api.post(`/investigations/${convId}/challenges/${challengeId}/open-session`);
    return res.data;
  },
  resolveChallenge: async (convId: string, challengeId: string, manualAnswer?: string) => {
    const res = await api.post(`/investigations/${convId}/challenges/${challengeId}/resolve`, {
      manual_answer: manualAnswer,
    });
    return res.data;
  },
  cancelChallenge: async (convId: string, challengeId: string) => {
    const res = await api.post(`/investigations/${convId}/challenges/${challengeId}/cancel`);
    return res.data;
  },

  // ── Chat Adapter ─────────────────────────────────────────────────────────
  // Silently create a conversation (investigation) from the first user message
  createConversation: async (firstMessage: string, purpose = 'scam_evidence_collection') => {
    // Derive a title from the first message (first 60 chars, trimmed)
    const title = firstMessage.trim().slice(0, 60);
    const res = await api.post<Investigation>('/investigations', {
      name: title || 'New conversation',
      purpose,
      authorization_acknowledged: true,
    });
    return res.data;
  },

  // List conversations (investigations, excluding deleted)
  listConversations: async () => {
    const res = await api.get<Investigation[]>('/investigations');
    return res.data;
  },

  // Rename a conversation
  renameConversation: async (id: string, title: string) => {
    const res = await api.patch<Investigation>(`/investigations/${id}`, { name: title });
    return res.data;
  },

  // Stream URL for challenge updates (SSE)
  getChallengeStreamUrl: (convId: string, challengeId: string) =>
    `/api/investigations/${convId}/challenges/${challengeId}/stream`,

  // Send conversational chat message to AI
  sendChatMessage: async (
    convId: string,
    message: string,
    history?: Array<{ role: string; content: string }>,
    scanMode: ScanMode = 'Local-tools scan'
  ) => {
    const res = await api.post<{
      reply: string;
      intent: string;
      extracted_indicators: Indicator[];
      scan_plan: ScanPlan | null;
    }>(`/investigations/${convId}/chat`, {
      message,
      history,
      scan_mode: scanMode,
    });
    return res.data;
  },
};
