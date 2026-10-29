export type ScanMode =
  | 'Offline evidence analysis'
  | 'Local-tools scan'
  | 'Approved external scan';

export type ConfidenceLabel =
  | 'observed'
  | 'corroborated'
  | 'possible_lead'
  | 'unverified'
  | 'contradicted';

export type IndicatorType =
  | 'username'
  | 'instagram_username'
  | 'email'
  | 'phone'
  | 'domain'
  | 'url'
  | 'ip'
  | 'crypto_address'
  | 'upi_vpa'
  | 'image_file'
  | 'chat_export'
  | 'file_hash';

export interface Indicator {
  id: string;
  investigation_id: string;
  type: IndicatorType;
  raw_value: string;
  normalized_value: string;
  value_hash: string;
  notes?: string;
  created_at: string;
}

export interface EvidenceItem {
  type: string;
  value: string;
  source: string;
  captured_at: string;
}

export interface Finding {
  id: string;
  investigation_id: string;
  indicator_id: string;
  provider: string;
  category: string;
  input_type: string;
  input_hash: string;
  status: 'success' | 'empty' | 'error' | 'not_configured' | 'rate_limited' | 'disabled';
  observed_at: string;
  source_url: string;
  observed_value: string;
  data: Record<string, any>;
  evidence: EvidenceItem[];
  confidence_label: ConfidenceLabel;
  confidence_reason: string;
  warnings: string[];
  identity_claim: boolean;
}

export interface Investigation {
  id: string;
  name: string;
  purpose: string;
  authorization_acknowledged: boolean;
  status: 'active' | 'archived' | 'deleted';
  notes: string;
  indicators_count: number;
  findings_count: number;
  created_at: string;
  updated_at: string;
}

export interface ScanPlanItem {
  id: string;
  tool_or_provider_id: string;
  name: string;
  type: 'local_tool' | 'external_api';
  indicator_id: string;
  indicator_type: string;
  indicator_masked: string;
  requires_network: boolean;
  requires_api_key: boolean;
  is_key_configured: boolean;
  expected_requests: number;
  visibility_warning?: string;
  third_party_sharing_warning?: string;
  relevance_reason: string;
}

export interface ScanPlan {
  investigation_id: string;
  scan_mode: ScanMode;
  total_steps: number;
  steps: ScanPlanItem[];
  requires_approval: boolean;
  estimated_duration_seconds: number;
  warnings: string[];
}

export interface ProviderMetadata {
  id: string;
  name: string;
  category: string;
  type: 'local_binary' | 'public_api' | 'optional_api' | 'disabled_active_probe';
  supported_indicators: string[];
  status: 'implemented' | 'configured' | 'available' | 'rate_limited' | 'not_configured' | 'disabled' | 'terms_restricted' | 'unknown';
  is_network_enabled: boolean;
  requires_key: boolean;
  is_key_configured: boolean;
  free_tier_status: string;
  docs_url: string;
  terms_url: string;
  privacy_notes: string;
  limitations: string;
  enabled_by_default: boolean;
}

export interface GraphNode {
  id: string;
  label: string;
  type: string;
  category: string;
  data: Record<string, any>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  relation_type: string;
  provider: string;
  confidence: string;
  identity_claim: boolean;
}

export interface CorrelationGraph {
  investigation_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export type ChallengeStatusType =
  | 'awaiting_human_verification'
  | 'resolved'
  | 'blocked_by_challenge'
  | 'cancelled'
  | 'timeout';

export type ChallengeType = 'browser_relay' | 'static_image';

export interface Challenge {
  id: string;
  investigation_id: string;
  provider: string;
  challenge_type: ChallengeType;
  status: ChallengeStatusType;
  target_url?: string;
  challenge_image_base64?: string;
  created_at: string;
  expires_at?: string;
  resolved_at?: string;
}

export interface InputEventData {
  type: 'click' | 'move' | 'type' | 'keydown' | 'keyup';
  x?: number;
  y?: number;
  button?: string;
  key?: string;
  text?: string;
}
