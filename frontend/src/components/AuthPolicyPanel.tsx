import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Check, KeyRound, Lock, RefreshCw, ShieldCheck, X } from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { AuthPolicySummary } from "../types/api";

export function AuthPolicyPanel() {
  const [policy, setPolicy] = useState<AuthPolicySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadPolicy = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      setPolicy(await api.authPolicy());
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось загрузить политику.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPolicy();
  }, [loadPolicy]);

  if (loading) {
    return (
      <div className="card-surface p-6 text-sm text-[#526058]" data-testid="auth-policy-panel">
        Загрузка параметров модуля авторизации...
      </div>
    );
  }

  if (errorMsg || !policy) {
    return (
      <div
        role="alert"
        className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
        <span>{errorMsg ?? "Данные политики недоступны."}</span>
      </div>
    );
  }

  const allPermissions = Array.from(
    new Set(policy.rbac_matrix.flatMap((item) => item.permissions)),
  ).sort();

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="auth-policy-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-[#0E1713]">
              1. Как работает замок: правила входа и матрица ролей
            </h2>
            <p className="text-sm text-[#526058]">
              Сколько действует сессия, когда включается блокировка от подбора пароля и кто что может нажимать.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadPolicy()}
          className="btn-touch inline-flex items-center gap-2 border border-black/12 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
        >
          <span>Обновить политику</span>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card-surface card-interactive p-5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#526058]">
            <KeyRound className="h-3.5 w-3.5 text-[#115E35]" />
            <span>Токены и Cookies</span>
          </div>
          <p className="font-mono text-xl font-bold text-[#0E1713]">
            {policy.access_token_ttl_seconds}s / {Math.round(policy.refresh_token_ttl_seconds / 86400)}d
          </p>
          <p className="text-xs text-[#526058]">
            HttpOnly={String(policy.cookie_httponly)} · SameSite={policy.cookie_samesite}
          </p>
        </div>

        <div className="card-surface card-interactive p-5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#526058]">
            <Lock className="h-3.5 w-3.5 text-amber-600" />
            <span>Brute-Force Lockout</span>
          </div>
          <p className="font-mono text-xl font-bold text-[#0E1713]">
            {policy.lockout_max_attempts} попыток / {policy.lockout_duration_seconds}s
          </p>
          <p className="text-xs text-[#526058]">HTTP 423 Locked + Retry-After</p>
        </div>

        <div className="card-surface card-interactive p-5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#526058]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#4D9E18]" />
            <span>Пороги Step-Up</span>
          </div>
          <p className="font-mono text-xl font-bold text-[#0E1713]">
            {policy.step_up_amount_threshold} RUB
          </p>
          <p className="text-xs text-[#526058]">Crypto: ≥500 USDT · ≥0.25 ETH · ≥0.01 BTC</p>
        </div>

        <div className="card-obsidian p-5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-white/65">
            <KeyRound className="h-3.5 w-3.5 text-[#A3E635]" />
            <span>Парольная политика</span>
          </div>
          <p className="font-mono text-xl font-bold text-white">
            {policy.password_min_length}–{policy.password_max_length} симв.
          </p>
          <p className="text-xs text-[#A3E635]">Argon2id · 4 класса + анти-словарь</p>
        </div>
      </section>

      <section className="card-surface p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold text-[#0E1713]">
            Ваши активные права ({policy.current_role})
          </h3>
          <span className="rounded-full bg-[#A3E635]/30 px-3 py-0.5 font-mono text-xs font-semibold text-[#115E35]">
            {policy.current_permissions.length} разрешений
          </span>
        </div>
        <div className="flex flex-wrap gap-2" data-testid="current-permissions-list">
          {policy.current_permissions.map((perm) => (
            <code
              key={perm}
              className="rounded-full border border-[#115E35]/20 bg-[#F3F4EE] px-3 py-1 font-mono text-xs font-medium text-[#115E35]"
            >
              {perm}
            </code>
          ))}
        </div>
      </section>

      <section className="space-y-3 md:hidden" data-testid="rbac-matrix-mobile">
        {policy.rbac_matrix.map((entry) => (
          <div key={entry.role} className="card-surface p-4 space-y-2.5">
            <div>
              <p className="font-bold text-[#0E1713]">
                {entry.role} — {entry.name}
              </p>
              <p className="text-xs text-[#526058]">{entry.description}</p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {entry.permissions.map((perm) => (
                <code
                  key={perm}
                  className="rounded-full bg-[#F3F4EE] border border-black/10 px-2.5 py-0.5 font-mono text-[11px] text-[#0E1713]"
                >
                  {perm}
                </code>
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="card-surface hidden md:block">
        <div className="overflow-hidden rounded-[18px]">
          <div className="border-b border-black/8 bg-[#FAFBF7] px-5 py-3.5">
            <h3 className="text-sm font-bold text-[#0E1713]">Матрица разграничения прав (RBAC)</h3>
          </div>
          <div className="overflow-x-auto">
          <table className="w-full text-left text-xs" data-testid="rbac-matrix-table">
            <thead className="border-b border-black/8 bg-[#F3F4EE] uppercase tracking-wider text-[#526058]">
              <tr>
                <th className="px-4 py-3">Разрешение (Permission)</th>
                {policy.rbac_matrix.map((entry) => (
                  <th key={entry.role} className="px-4 py-3 text-center">
                    <span
                      className={
                        entry.role === policy.current_role
                          ? "rounded-full bg-[#A3E635] px-2.5 py-0.5 font-bold text-[#0E1713]"
                          : "font-semibold text-[#0E1713]"
                      }
                    >
                      {entry.role}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-black/6">
              {allPermissions.map((perm) => (
                <tr key={perm} className="hover:bg-[#F3F4EE]/60 transition-colors">
                  <td className="px-4 py-2.5 font-mono font-medium text-[#0E1713]">{perm}</td>
                  {policy.rbac_matrix.map((entry) => {
                    const granted = entry.permissions.includes(perm);
                    return (
                      <td key={`${entry.role}-${perm}`} className="px-4 py-2.5 text-center">
                        {granted ? (
                          <span
                            className="inline-flex items-center justify-center rounded-full bg-[#A3E635]/35 p-1 text-[#115E35]"
                            title="Разрешено"
                          >
                            <Check className="h-3.5 w-3.5" aria-hidden="true" />
                          </span>
                        ) : (
                          <span
                            className="inline-flex items-center justify-center rounded-full bg-stone-100 p-1 text-stone-400"
                            title="Запрещено"
                          >
                            <X className="h-3.5 w-3.5" aria-hidden="true" />
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      </section>
    </div>
  );
}
