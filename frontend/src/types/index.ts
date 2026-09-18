export type RiskLevel = "low" | "medium" | "high" | "critical";
export type TransactionStatus = "pending" | "approved" | "declined" | "flagged" | "under_review";
export type AlertStatus = "open" | "investigating" | "resolved_fraud" | "resolved_false_positive" | "escalated";
export type AlertType =
  | "high_risk_transaction"
  | "velocity_breach"
  | "anomaly_detected"
  | "account_takeover"
  | "fraud_ring"
  | "unusual_location"
  | "device_mismatch"
  | "large_transaction";
export type CaseStatus = "open" | "investigating" | "pending_evidence" | "escalated" | "closed_fraud" | "closed_cleared";
export type CasePriority = "critical" | "high" | "medium" | "low";
export type UserRole = "super_admin" | "admin" | "analyst" | "viewer" | "client";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  tenant_id?: string;
  last_login?: string;
  created_at: string;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isLoading: boolean;
}

export interface Transaction {
  id: string;
  external_id?: string;
  amount: number;
  currency: string;
  sender_account: string;
  receiver_account: string;
  sender_name?: string;
  receiver_name?: string;
  merchant_category?: string;
  payment_method: string;
  provider?: string;
  ip_address?: string;
  location_country?: string;
  location_city?: string;
  is_vpn: boolean;
  is_proxy: boolean;
  fraud_score?: number;
  anomaly_score?: number;
  velocity_score?: number;
  risk_level?: RiskLevel;
  fraud_reasons?: string[];
  status: TransactionStatus;
  is_fraud_confirmed?: boolean;
  processing_time_ms?: number;
  created_at: string;
}

export interface Alert {
  id: string;
  transaction_id?: string;
  case_id?: string;
  alert_type: AlertType;
  status: AlertStatus;
  fraud_score: number;
  priority: number;
  title: string;
  description?: string;
  metadata?: Record<string, unknown>;
  resolved_by?: string;
  resolution_note?: string;
  resolved_at?: string;
  created_at: string;
}

export interface CaseNote {
  id: string;
  author_name: string;
  content: string;
  created_at: string;
}

export interface Case {
  id: string;
  case_number: string;
  title: string;
  description?: string;
  status: CaseStatus;
  priority: CasePriority;
  subject_account?: string;
  suspect_accounts?: string[];
  tags?: string[];
  assignee_id?: string;
  total_amount_at_risk?: number;
  transaction_count: number;
  notes: CaseNote[];
  created_at: string;
  updated_at: string;
}

export interface DashboardOverview {
  total_transactions: number;
  transactions_24h: number;
  fraud_detected_24h: number;
  fraud_rate_24h: number;
  open_alerts: number;
  open_cases: number;
  volume_24h_zmw: number;
  avg_fraud_score_24h: number;
}

export interface EvaluationBundle {
  name: string;
  path: string;
  version_tag?: string;
  training_mode?: string;
  trained_on?: number;
  real_samples?: number;
  synthetic_samples?: number;
  synthetic_only?: boolean;
  public_data_only?: boolean;
  is_active: boolean;
}

export interface EvaluationMetricBlock {
  threshold?: number;
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1?: number;
  alerts_per_1000?: number;
  auc?: number | null;
}

export interface BundleEvaluationReport {
  bundle: {
    path: string;
    version_tag?: string;
    training_mode?: string;
    trained_on?: number;
    real_samples?: number;
    synthetic_samples?: number;
    synthetic_only?: boolean;
    public_data_only?: boolean;
  };
  dataset: {
    path: string;
    rows: number;
    labeled_rows: number;
    header_mapping: Record<string, string>;
  };
  score_summary: {
    mean_score: number;
    max_score: number;
    min_score: number;
    critical_rate: number;
    high_rate: number;
    medium_rate: number;
    low_rate: number;
  };
  evaluation_metrics: {
    labeled_rows?: number;
    fraud_rate?: number;
    shadow_high_risk?: EvaluationMetricBlock;
    classifier_threshold?: EvaluationMetricBlock;
  };
  top_reasons: { reason: string; count: number }[];
  flagged_breakdown: {
    providers: { provider: string; count: number }[];
    merchant_categories: { merchant_category: string; count: number }[];
  };
  top_alerts: {
    row_index: number;
    score: number;
    classifier_score: number;
    risk_level: string;
    sender_account: string;
    receiver_account: string;
    amount: number;
    provider?: string;
    merchant_category?: string;
    label?: boolean | null;
    reasons: string[];
  }[];
  limitations: string[];
}

export interface MultiBundleEvaluationReport {
  dataset: {
    path: string;
    rows: number;
    labeled_rows: number;
    header_mapping: Record<string, string>;
  };
  bundle_reports: BundleEvaluationReport[];
}

export type FloraDeploymentType = "normal" | "extension" | "api" | "embedded" | "agent";
export type FloraDeploymentStatus = "active" | "degraded" | "inactive";
export type FloraEnrollmentStatus = "active" | "revoked" | "expired";
export type FloraAgentStatus = "online" | "offline" | "degraded";
export type FloraActionType = "allow" | "review" | "hold" | "block" | "enrich" | "alert" | "escalate";
export type FloraActionStatus = "pending" | "approved" | "executed" | "rejected" | "failed";

export interface FloraPolicyVersion {
  id: string;
  version_tag: string;
  rules: Record<string, unknown>;
  thresholds?: Record<string, unknown> | null;
  notes?: string | null;
  created_at: string;
}

export interface FloraPolicy {
  id: string;
  tenant_id?: string | null;
  name: string;
  description?: string | null;
  active_version_id?: string | null;
  scope?: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  versions: FloraPolicyVersion[];
}

export interface FloraDeployment {
  id: string;
  tenant_id?: string | null;
  name: string;
  deployment_type: FloraDeploymentType;
  status: FloraDeploymentStatus;
  policy_id?: string | null;
  model_bundle?: Record<string, unknown> | null;
  config?: Record<string, unknown> | null;
  last_seen_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FloraEnrollmentToken {
  id: string;
  tenant_id?: string | null;
  deployment_id?: string | null;
  token: string;
  label: string;
  status: FloraEnrollmentStatus;
  expires_at?: string | null;
  max_uses: number;
  use_count: number;
  revoked_reason?: string | null;
  created_by?: string | null;
  metadata?: Record<string, unknown> | null;
  redeemed_at?: string | null;
  revoked_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FloraAgent {
  id: string;
  tenant_id?: string | null;
  deployment_id?: string | null;
  device_id?: string | null;
  agent_key: string;
  name: string;
  agent_type: string;
  status: FloraAgentStatus;
  version?: string | null;
  capabilities?: string[] | null;
  config?: Record<string, unknown> | null;
  health_score: number;
  has_auth_token: boolean;
  last_heartbeat_at?: string | null;
  last_secret_rotated_at?: string | null;
  enrollment_token_id?: string | null;
  enrolled_at?: string | null;
  disconnected_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FloraSignal {
  id: string;
  tenant_id?: string | null;
  deployment_id?: string | null;
  agent_id?: string | null;
  source: string;
  event_type: string;
  correlation_id?: string | null;
  payload: Record<string, unknown>;
  risk_score: number;
  status: string;
  created_at: string;
  processed_at?: string | null;
}

export interface FloraAction {
  id: string;
  signal_id?: string | null;
  tenant_id?: string | null;
  action_type: FloraActionType;
  status: FloraActionStatus;
  reason?: string | null;
  target?: Record<string, unknown> | null;
  action_metadata?: Record<string, unknown> | null;
  executed_at?: string | null;
  created_at: string;
}

export interface FloraAudit {
  id: string;
  action_id: string;
  actor: string;
  status: string;
  message?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface FloraDashboard {
  status: string;
  deployments: FloraDeployment[];
  agents: FloraAgent[];
  devices: FloraDevice[];
  groups: FloraGroup[];
  policies: FloraPolicy[];
  recent_signals: FloraSignal[];
  recent_actions: FloraAction[];
  recent_audits: FloraAudit[];
  counters: Record<string, number>;
}

export interface FloraAgentRegisterResponse {
  id: string;
  agent_key: string;
  agent_secret?: string | null;
  agent_auth_token?: string | null;
  status: FloraAgentStatus;
  message: string;
  installer_hint?: string | null;
}

export interface FloraEnrollmentAudit {
  id: string;
  enrollment_token_id: string;
  action: string;
  actor: string;
  message?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export type FloraDeviceType = "desktop" | "mobile" | "server" | "edge" | "pos" | "atm";

export interface FloraDevice {
  id: string;
  tenant_id?: string | null;
  device_name: string;
  device_type: FloraDeviceType;
  os?: string | null;
  os_version?: string | null;
  hardware_info?: Record<string, unknown> | null;
  ip_address?: string | null;
  last_location?: string | null;
  public_key?: string | null;
  is_active: boolean;
  registered_at: string;
  last_seen_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FloraGroup {
  id: string;
  tenant_id?: string | null;
  name: string;
  description?: string | null;
  policy_id?: string | null;
  is_active: boolean;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface FloraGroupMember {
  id: string;
  group_id: string;
  agent_id?: string | null;
  device_id?: string | null;
  added_at: string;
}

export interface FraudTrendPoint {
  date: string;
  total: number;
  fraud_count: number;
  avg_score: number;
  fraud_rate: number;
}

export interface LiveTransaction {
  event: string;
  data: {
    id: string;
    amount: number;
    currency: string;
    fraud_score: number;
    risk_level: RiskLevel;
    sender_account: string;
    alert_id?: string;
  };
}

export type ReportStatus = "pending" | "verified" | "rejected";
export type ApiKeyTier = "free" | "starter" | "business" | "enterprise";

export interface ScamReport {
  id: string;
  phone_number: string;
  category: string;
  description: string;
  message_text?: string | null;
  reporter_email?: string;
  evidence_urls?: string[] | null;
  evidence_description?: string | null;
  status: ReportStatus;
  review_notes?: string | null;
  reviewed_by_user_id?: string | null;
  reviewed_at?: string | null;
  upvotes: number;
  created_at: string;
}

export interface CommunityStats {
  total_reports: number;
  verified_reports: number;
  pending_reports: number;
  unique_numbers_reported: number;
  unique_numbers_verified: number;
}

export interface CommunityModerationStats {
  total_reports: number;
  pending_reports: number;
  verified_reports: number;
  rejected_reports: number;
  active_keys: number;
  total_lookups: number;
}

export interface BusinessApiKey {
  id: string;
  name: string;
  email: string;
  key_prefix: string;
  tier: ApiKeyTier;
  daily_limit: number;
  usage_today: number;
  total_lookups: number;
  is_active: boolean;
  created_at: string;
  last_used_at?: string | null;
}

export type TechniqueStatus = "active" | "gap" | "available";

export interface TechniqueDetection {
  engine: string;
  rule: string | null;
  score: number;
}

export interface Technique {
  id: string;
  name: string;
  description: string | null;
  status: TechniqueStatus;
  alert_count: number;
  detection_methods: string[];
  indicators: string[];
  detections: TechniqueDetection[];
}

export interface TacticTechnique extends Technique {
  tactic?: { id: string; name: string };
  mitigations?: string[];
  data_sources?: string[];
  recent_alerts?: { id: string; title: string; fraud_score: number; status: string; created_at: string }[];
}

export interface Tactic {
  id: string;
  name: string;
  description: string | null;
  techniques: Technique[];
}

export interface FraudMatrix {
  tactics: Tactic[];
}

export interface TacticOverview {
  id: string;
  name: string;
  description: string | null;
  technique_count: number;
  active_count: number;
  gap_count: number;
  alert_count: number;
}

export interface TacticOverviewResponse {
  tactics: TacticOverview[];
}

export type SubscriptionTier = "free" | "starter" | "business" | "enterprise";
export type SubscriptionStatus = "active" | "past_due" | "canceled" | "expired";

export interface SubscriptionPlan {
  id: string;
  tier: SubscriptionTier;
  name: string;
  description: string | null;
  price_zmw: number;
  daily_lookups: number;
  monthly_scoring: number;
  features: Record<string, boolean> | null;
  sort_order: number;
}

export interface TenantSubscription {
  id: string;
  tenant_id: string;
  plan_tier: SubscriptionTier;
  status: SubscriptionStatus;
  stripe_customer_id: string | null;
  current_period_end: string | null;
  scoring_used_this_month: number;
  lookups_used_today: number;
  billing_email: string | null;
  payment_method_last4: string | null;
  cancel_at_period_end: boolean;
  created_at: string;
}

export interface CheckoutSession {
  checkout_url: string;
  session_id: string;
}

export type TrainingBatchStatus = "pending" | "validating" | "valid" | "invalid" | "training" | "completed" | "failed";

export interface TrainingBatch {
  id: string;
  filename: string;
  original_filename: string;
  file_size_bytes: number;
  row_count: number;
  valid_rows: number;
  error_rows: number;
  status: TrainingBatchStatus;
  fraud_count: number;
  legit_count: number;
  model_version: string | null;
  errors: string[] | null;
  uploaded_by: string | null;
  created_at: string;
}

export interface TrainingBatchDetail extends TrainingBatch {
  preview_data: Record<string, string>[] | null;
  column_mapping: Record<string, string> | null;
}

export interface UploadTrainingDataResponse {
  batch_id: string;
  filename: string;
  row_count: number;
  status: string;
  preview: Record<string, string>[];
  message: string;
}

export interface ConfirmTrainingResponse {
  batch_id: string;
  status: string;
  valid_rows: number;
  error_rows: number;
  retrain_triggered: boolean;
  message: string;
}

export interface TrainingOverview {
  total_batches: number;
  total_samples: number;
  total_fraud: number;
  total_legit: number;
  recent_batches: TrainingBatch[];
}

export type InputType = "domain" | "company" | "phone" | "email" | "person" | "deep_search";
export type FindingStatus = "clean" | "info" | "warning" | "critical";
export type LeadRiskLevel = "safe" | "suspicious" | "likely_fraud" | "confirmed_scam";
export type DeepSearchJobStatus = "pending" | "running" | "completed" | "partial" | "failed";

export interface LeadFinding {
  id: string;
  check_type: string;
  status: FindingStatus;
  title: string;
  description: string | null;
  score_impact: number;
  source: string | null;
  source_url: string | null;
  details: Record<string, unknown>;
  occurred_at: string | null;
  created_at: string | null;
}

export interface TimelineEvent {
  event_date: string;
  title: string;
  description: string | null;
  check_type: string;
  status: FindingStatus;
  source: string | null;
}

export interface LeadInvestigation {
  id: string;
  input_type: InputType;
  input_value: string;
  normalized_value: string | null;
  overall_score: number;
  risk_level: LeadRiskLevel;
  verdict: string;
  summary: string | null;
  finding_count: number;
  critical_count: number;
  warning_count: number;
  info_count: number;
  clean_count: number;
  completed: boolean;
  created_by: string | null;
  created_at: string;
  completed_at: string | null;
  status?: DeepSearchJobStatus;
  error_message?: string | null;
  subject_name?: string | null;
  known_limitations?: string[];
  findings: LeadFinding[];
  timeline: TimelineEvent[];
  grouped_findings: Record<string, LeadFinding[]>;
}

export interface DeepSearchSubmitResponse {
  investigation_id: string;
  status: DeepSearchJobStatus;
  poll_url: string;
}
