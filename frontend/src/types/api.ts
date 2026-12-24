export type RoleCode = "Client" | "Operator" | "Compliance" | "Admin";
export type AccountStatus = "ACTIVE" | "LOCKED" | "DISABLED";
export type OperationStatus = "PENDING" | "REVIEW" | "APPROVED" | "REJECTED";
export type TransferRail = "BANK" | "CRYPTO";
export type BankCurrencyCode = "RUB" | "USD" | "EUR";
export type CryptoCurrencyCode = "USDT" | "BTC" | "ETH";
export type CurrencyCode = BankCurrencyCode | CryptoCurrencyCode;
export type AuditOutcome = "SUCCESS" | "FAILURE" | "BLOCKED" | "ALERT";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: RoleCode;
  permissions: string[];
  status: AccountStatus;
  totp_enabled: boolean;
  created_at: string;
}

export interface AuthOutcome {
  status: string;
  mfa_required: boolean;
  user: UserProfile | null;
  step_up_expires_at: string | null;
}

export interface MfaSetupBundle {
  secret: string;
  otpauth_uri: string;
  qr_svg: string;
}

export interface MfaEnableConfirm {
  totp_enabled: boolean;
  recovery_codes: string[];
}

export interface SessionItem {
  id: string;
  device_label: string;
  ip_address: string;
  created_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface RevokeResult {
  revoked_count: number;
  message: string;
}

export interface OperationItem {
  id: string;
  owner_user_id: string;
  transfer_rail: TransferRail;
  recipient_account: string;
  amount: string;
  currency: CurrencyCode;
  description: string;
  status: OperationStatus;
  requires_step_up: boolean;
  step_up_verified_at: string | null;
  reviewed_by_id: string | null;
  review_note: string | null;
  created_at: string;
}

export interface AdminUserItem {
  id: string;
  email: string;
  full_name: string;
  role: RoleCode;
  status: AccountStatus;
  failed_login_attempts: number;
  locked_until: string | null;
  totp_enabled: boolean;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  actor_user_id: string | null;
  event_type: string;
  outcome: AuditOutcome;
  ip_address: string;
  user_agent: string;
  request_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}

export interface RoleMatrixEntry {
  role: RoleCode;
  name: string;
  description: string;
  permissions: string[];
}

export interface AuthPolicySummary {
  access_token_ttl_seconds: number;
  refresh_token_ttl_seconds: number;
  mfa_challenge_ttl_seconds: number;
  lockout_max_attempts: number;
  lockout_duration_seconds: number;
  step_up_amount_threshold: string;
  password_min_length: number;
  password_max_length: number;
  cookie_samesite: string;
  cookie_httponly: boolean;
  current_role: RoleCode;
  current_permissions: string[];
  rbac_matrix: RoleMatrixEntry[];
}

export interface QaIntegrationPoint {
  layer: string;
  component: string;
  contract: string;
  protects: string;
}

export interface QaScenarioItem {
  id: string;
  title: string;
  actor: string;
  linked_cases: string[];
  integration_points: string;
  summary: string;
}

export interface QaTestCaseItem {
  id: string;
  requirement_id: string;
  technique: string;
  level: string;
  title: string;
}

export interface QaDatasetItem {
  id: string;
  filename: string;
  title: string;
  technique: string;
  cases_count: number;
  preview_rows: Record<string, unknown>[];
}

export interface QaMetricsSummary {
  total_scenarios: number;
  total_cases: number;
  total_dataset_rows: number;
  target_coverage_pct: number;
  observed_tests_passed: number | null;
  observed_tests_total: number | null;
  observed_duration_sec: number | null;
  observed_coverage_pct: number | null;
  junit_xml_available: boolean;
  allure_report_available: boolean;
}

export interface QaOverview {
  integration_points: QaIntegrationPoint[];
  scenarios: QaScenarioItem[];
  test_cases: QaTestCaseItem[];
  datasets: QaDatasetItem[];
  metrics: QaMetricsSummary;
}

export interface EvaluatePolicyPayload {
  mode: "password" | "rbac" | "step_up";
  password?: string;
  role?: RoleCode;
  permission?: string;
  transfer_rail?: TransferRail;
  currency?: CurrencyCode;
  amount?: string;
}

export interface EvaluatePolicyResult {
  mode: string;
  passed: boolean;
  summary: string;
  details: Record<string, unknown>;
}

export interface DemoRoleDescriptor {
  role: RoleCode;
  label: string;
  hint: string;
}

export interface DemoStatusResponse {
  enabled: boolean;
  roles: DemoRoleDescriptor[];
}
