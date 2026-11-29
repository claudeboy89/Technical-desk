export type OperatorStatus = "active" | "paused" | "disabled" | "error";
export type ConnectorType =
  | "official_api"
  | "authorized_feed"
  | "public_source"
  | "browser_automation"
  | "simulated";

export interface Operator {
  id: string;
  slug: string;
  name: string;
  country: string | null;
  jurisdiction: string | null;
  status: OperatorStatus;
  connector_type: ConnectorType;
  connector_verified: boolean;
  available_sports: string[];
  available_markets: string[];
  max_poll_frequency_seconds: number;
  rate_limit_notes: string | null;
  error_count: number;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export type AgentStatus = "running" | "paused" | "stopped" | "error";

export interface AgentConfiguration {
  poll_interval_seconds: number;
  active_days: number[];
  active_from: string | null;
  active_to: string | null;
  sport_slugs: string[];
  market_slugs: string[];
  max_quote_age_seconds: number;
}

export interface Agent {
  id: string;
  operator_id: string;
  status: AgentStatus;
  last_run_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
  consecutive_errors: number;
  configuration: AgentConfiguration | null;
  effective_poll_interval_seconds: number;
  poll_interval_clamped: boolean;
}

export type MatchPhase = "prematch" | "live";
export type SurebetStatus = "detected" | "stale" | "invalidated" | "expired";

export interface SurebetLeg {
  operator_id: string;
  selection: string;
  odds: string;
  fetched_at?: string;
}

export interface EventSummary {
  competition: string;
  home_team: string;
  away_team: string;
  starts_at: string;
  is_live: boolean;
  live_minute: number | null;
  live_score_home: number | null;
  live_score_away: number | null;
}

export interface Surebet {
  id: string;
  event_id: string;
  event: EventSummary;
  sport_slug: string;
  market_slug: string;
  match_phase: MatchPhase;
  legs: SurebetLeg[];
  implied_probability_sum: string;
  roi_percent: string;
  status: SurebetStatus;
  detected_at: string;
  max_quote_age_seconds: number;
}

export type ExecutionStatus =
  | "selected"
  | "validating"
  | "prepared"
  | "authorized"
  | "submitting"
  | "completed"
  | "partial"
  | "failed"
  | "cancelled"
  | "closed_with_exposure";

export type ExecutionLegStatus =
  | "prepared"
  | "submitted"
  | "accepted"
  | "rejected"
  | "pending"
  | "unknown"
  | "voided"
  | "settled";

export interface ExecutionLeg {
  id: string;
  operator_id: string;
  selection: string;
  requested_odds: string;
  requested_stake: string;
  accepted_odds: string | null;
  accepted_stake: string | null;
  status: ExecutionLegStatus;
  operator_bet_id: string | null;
  error_message: string | null;
}

export interface Execution {
  id: string;
  surebet_id: string;
  user_id: string;
  status: ExecutionStatus;
  requested_capital: string;
  revalidated_roi_percent: string | null;
  expected_profit: string | null;
  last_error: string | null;
  authorized_at: string | null;
  closed_at: string | null;
  legs: ExecutionLeg[];
  created_at: string;
  updated_at: string;
}

export interface Exposure {
  accepted_selections: string[];
  uncovered_selections: string[];
  committed_capital: string;
  at_risk_amount: string;
}

export interface CoverageAlternative {
  operator_slug: string;
  selection: string;
  odds: string;
  fetched_at: string;
}

export interface ExecutionReconcileResult {
  execution: Execution;
  exposure: Exposure | null;
  coverage_alternatives: CoverageAlternative[];
}

export interface Bankroll {
  currency: string;
  available_capital: string;
  committed_capital: string;
  reserved_capital: string;
  realized_profit: string;
  realized_loss: string;
}

export interface RadarLeg {
  bookmaker: string;
  selection: string;
  odds: string;
}

export interface RadarAlert {
  id: string;
  sport_key: string;
  competition: string;
  home_team: string;
  away_team: string;
  starts_at: string;
  legs: RadarLeg[];
  implied_probability_sum: number;
  roi_percent: number;
  detected_at: string;
}

export interface RadarScanResult {
  events_checked: number;
  alerts_found: RadarAlert[];
}

export interface RuntimeConfig {
  scanner_enabled: boolean;
  prematch_scan_interval_seconds: number;
  live_scan_interval_seconds: number;
  min_roi_percent: number;
  default_stake_cop: number;
  real_execution_enabled: boolean;
}
