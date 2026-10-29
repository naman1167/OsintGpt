import type { Investigation, Finding, Indicator, ScanPlan, CorrelationGraph, Challenge, ScanMode } from './index';

// ── Conversation (maps to Investigation internally) ──────────────────────────
export interface Conversation {
  id: string;           // = investigation.id
  title: string;        // derived from first message
  preview: string;      // first ~60 chars of last message
  status: 'active' | 'archived';
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

// ── Attached file ────────────────────────────────────────────────────────────
export interface AttachedFile {
  id: string;
  name: string;
  size: number;
  type: string;
  dataUrl?: string;   // preview for images
  file: File;
}

// ── Tool progress ────────────────────────────────────────────────────────────
export type ToolStatus = 'running' | 'done' | 'error' | 'skipped' | 'needs_human';
export interface ToolProgressItem {
  id: string;
  label: string;
  status: ToolStatus;
  detail?: string;
}

// ── Chat message ─────────────────────────────────────────────────────────────
export type MessageRole = 'user' | 'assistant' | 'system';
export type CardType =
  | 'tool_progress'
  | 'scan_plan'
  | 'approval_gate'
  | 'findings_grid'
  | 'challenge_alert'
  | 'export_ready';

export interface ChatCard {
  type: CardType;
  data: unknown;
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
  timestamp: Date;
  card?: ChatCard;
  isStreaming?: boolean;
}

// ── Card data shapes ─────────────────────────────────────────────────────────
export interface ToolProgressCardData {
  items: ToolProgressItem[];
  convId: string;
}

export interface ScanPlanCardData {
  plan: ScanPlan;
  convId: string;
  scanMode: ScanMode;
}

export interface ApprovalCardData {
  plan: ScanPlan;
  convId: string;
  scanMode: ScanMode;
}

export interface FindingsCardData {
  findings: Finding[];
  convId: string;
}

export interface ChallengeCardData {
  challenges: Challenge[];
  convId: string;
}

// ── Drawer ───────────────────────────────────────────────────────────────────
export type DrawerTab = 'sources' | 'evidence' | 'graph' | 'timeline' | 'tools' | 'export' | 'retention';

export interface DrawerState {
  open: boolean;
  tab: DrawerTab;
  convId: string;
  graph?: CorrelationGraph;
  findings?: Finding[];
  indicators?: Indicator[];
  investigation?: Investigation;
}

// ── Re-exports for convenience ────────────────────────────────────────────────
export type { ScanMode, Finding, Indicator, ScanPlan, CorrelationGraph, Challenge };
