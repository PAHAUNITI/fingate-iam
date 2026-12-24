import type {
  AdminUserItem,
  ApiErrorBody,
  AuditLogItem,
  AuthOutcome,
  AuthPolicySummary,
  CurrencyCode,
  DemoStatusResponse,
  EvaluatePolicyPayload,
  EvaluatePolicyResult,
  MfaEnableConfirm,
  MfaSetupBundle,
  OperationItem,
  QaOverview,
  RevokeResult,
  RoleCode,
  AccountStatus,
  SessionItem,
  TransferRail,
  UserProfile,
} from "../types/api";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly retryAfterSeconds: number | null;

  constructor(
    message: string,
    status: number,
    code: string,
    details: Record<string, unknown> = {},
    retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

function readCsrfCookie(): string {
  const parts = document.cookie ? document.cookie.split(";") : [];
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith("fg_csrf=")) {
      return decodeURIComponent(trimmed.slice("fg_csrf=".length));
    }
  }
  return "";
}

let inFlightRefresh: Promise<boolean> | null = null;

async function refreshSingleFlight(): Promise<boolean> {
  if (inFlightRefresh) {
    return inFlightRefresh;
  }
  inFlightRefresh = (async () => {
    try {
      const csrf = readCsrfCookie();
      if (!csrf) return false;
      const res = await fetch("/api/auth/refresh", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrf },
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      inFlightRefresh = null;
    }
  })();
  return inFlightRefresh;
}

async function parseError(res: Response): Promise<ApiClientError> {
  const retryRaw = res.headers.get("Retry-After");
  const retryAfter = retryRaw ? Number.parseInt(retryRaw, 10) : null;
  try {
    const body = (await res.json()) as ApiErrorBody & { detail?: string };
    if (body.error) {
      return new ApiClientError(
        body.error.message ?? `HTTP ${res.status}`,
        res.status,
        body.error.code ?? "HTTP_ERROR",
        body.error.details ?? {},
        Number.isNaN(retryAfter) ? null : retryAfter,
      );
    }
    return new ApiClientError(
      typeof body.detail === "string" ? body.detail : "Ошибка валидации запроса",
      res.status,
      "VALIDATION_ERROR",
      {},
      Number.isNaN(retryAfter) ? null : retryAfter,
    );
  } catch {
    return new ApiClientError(`Ошибка сервера (${res.status})`, res.status, "HTTP_ERROR");
  }
}

async function requestJson<T>(
  path: string,
  options: { method?: string; body?: unknown; skipRefresh?: boolean } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    const csrf = readCsrfCookie();
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }

  const res = await fetch(path, {
    method,
    credentials: "include",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  if (res.status === 401 && !options.skipRefresh && !path.startsWith("/api/auth/")) {
    const refreshed = await refreshSingleFlight();
    if (refreshed) {
      return requestJson<T>(path, { ...options, skipRefresh: true });
    }
  }

  if (!res.ok) {
    throw await parseError(res);
  }
  return (await res.json()) as T;
}

export const api = {
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    pdn_consent: boolean;
    marketing_consent: boolean;
  }) =>
    requestJson<UserProfile>("/api/auth/register", {
      method: "POST",
      body: payload,
      skipRefresh: true,
    }),

  login: (payload: { email: string; password: string }) =>
    requestJson<AuthOutcome>("/api/auth/login", {
      method: "POST",
      body: payload,
      skipRefresh: true,
    }),

  demoStatus: () => requestJson<DemoStatusResponse>("/api/auth/demo-status"),

  demoLogin: (role: RoleCode) =>
    requestJson<AuthOutcome>("/api/auth/demo-login", {
      method: "POST",
      body: { role },
      skipRefresh: true,
    }),

  verifyMfa: (code: string) =>
    requestJson<AuthOutcome>("/api/auth/mfa/verify", {
      method: "POST",
      body: { code },
      skipRefresh: true,
    }),

  logout: () =>
    requestJson<{ status: string }>("/api/auth/logout", {
      method: "POST",
      skipRefresh: true,
    }),

  me: () => requestJson<UserProfile>("/api/auth/me"),

  authPolicy: () => requestJson<AuthPolicySummary>("/api/auth/policy"),

  setupMfa: () => requestJson<MfaSetupBundle>("/api/auth/mfa/setup", { method: "POST" }),

  confirmMfa: (code: string) =>
    requestJson<MfaEnableConfirm>("/api/auth/mfa/confirm", {
      method: "POST",
      body: { code },
    }),

  disableMfa: (payload: { password: string; code: string }) =>
    requestJson<{ totp_enabled: boolean }>("/api/auth/mfa/disable", {
      method: "POST",
      body: payload,
    }),

  listSessions: () => requestJson<SessionItem[]>("/api/sessions"),

  revokeSession: (sessionId: string) =>
    requestJson<RevokeResult>(`/api/sessions/${sessionId}`, { method: "DELETE" }),

  revokeAllSessions: () =>
    requestJson<RevokeResult>("/api/sessions/revoke-all", { method: "POST" }),

  listOperations: () => requestJson<OperationItem[]>("/api/operations"),

  createOperation: (payload: {
    transfer_rail: TransferRail;
    recipient_account: string;
    amount: string;
    currency: CurrencyCode;
    description: string;
    step_up_password?: string;
    step_up_totp_code?: string;
  }) =>
    requestJson<OperationItem>("/api/operations", { method: "POST", body: payload }),

  qaOverview: () => requestJson<QaOverview>("/api/qa/overview"),

  qaEvaluate: (payload: EvaluatePolicyPayload) =>
    requestJson<EvaluatePolicyResult>("/api/qa/evaluate", { method: "POST", body: payload }),

  reviewOperation: (
    operationId: string,
    payload: { decision: "APPROVED" | "REJECTED"; review_note: string },
  ) =>
    requestJson<OperationItem>(`/api/operations/${operationId}/review`, {
      method: "POST",
      body: payload,
    }),

  adminListUsers: () => requestJson<AdminUserItem[]>("/api/admin/users"),

  adminChangeRole: (
    userId: string,
    payload: { role: RoleCode; step_up_password?: string; step_up_totp_code?: string },
  ) =>
    requestJson<AdminUserItem>(`/api/admin/users/${userId}/role`, {
      method: "PATCH",
      body: payload,
    }),

  adminChangeStatus: (
    userId: string,
    payload: { status: AccountStatus; step_up_password?: string; step_up_totp_code?: string },
  ) =>
    requestJson<AdminUserItem>(`/api/admin/users/${userId}/status`, {
      method: "PATCH",
      body: payload,
    }),

  adminRevokeUserSessions: (userId: string) =>
    requestJson<RevokeResult>(`/api/admin/users/${userId}/revoke-sessions`, {
      method: "POST",
    }),

  listAuditLogs: (params?: { event_type?: string; outcome?: string }) => {
    const qs = new URLSearchParams();
    if (params?.event_type) qs.set("event_type", params.event_type);
    if (params?.outcome) qs.set("outcome", params.outcome);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<AuditLogItem[]>(`/api/audit-logs${suffix}`);
  },
};
