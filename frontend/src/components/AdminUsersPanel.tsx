import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, ShieldAlert, UserCog } from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { AccountStatus, AdminUserItem, RoleCode, UserProfile } from "../types/api";
import { StatusBadge } from "./StatusBadge";
import { StepUpModal } from "./StepUpModal";

interface AdminUsersPanelProps {
  currentUser: UserProfile;
}

type PendingAction =
  | { type: "role"; user: AdminUserItem; role: RoleCode }
  | { type: "status"; user: AdminUserItem; status: AccountStatus };

export function AdminUsersPanel({ currentUser }: AdminUsersPanelProps) {
  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [busy, setBusy] = useState(false);
  const [stepUpError, setStepUpError] = useState<string | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      setUsers(await api.adminListUsers());
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Ошибка загрузки пользователей.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  async function executeStepUpAction(creds: { password?: string; totpCode?: string }) {
    if (!pendingAction) return;
    setBusy(true);
    setStepUpError(null);
    try {
      if (pendingAction.type === "role") {
        await api.adminChangeRole(pendingAction.user.id, {
          role: pendingAction.role,
          step_up_password: creds.password,
          step_up_totp_code: creds.totpCode,
        });
      } else {
        await api.adminChangeStatus(pendingAction.user.id, {
          status: pendingAction.status,
          step_up_password: creds.password,
          step_up_totp_code: creds.totpCode,
        });
      }
      setPendingAction(null);
      await loadUsers();
    } catch (err) {
      setStepUpError(err instanceof ApiClientError ? err.message : "Ошибка Step-Up проверки.");
    } finally {
      setBusy(false);
    }
  }

  async function handleForceRevoke(userId: string) {
    setErrorMsg(null);
    try {
      await api.adminRevokeUserSessions(userId);
      await loadUsers();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось отозвать сессии.");
    }
  }

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="admin-users-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
            <UserCog className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-[#0E1713]">Управление ролями и доступом</h2>
            <p className="text-sm text-[#526058]">
              Смена ролей и блокировка учётных записей защищены Step-Up аутентификацией.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadUsers()}
          className="btn-touch inline-flex items-center gap-2 border border-black/12 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
        >
          <span>Обновить реестр</span>
          <RefreshCw className="h-4 w-4" />
        </button>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{errorMsg}</span>
        </div>
      )}

      <section className="space-y-3 md:hidden" data-testid="admin-users-cards-mobile">
        {loading ? (
          <div className="card-surface p-6 text-center text-sm text-[#526058]">
            Загрузка реестра...
          </div>
        ) : (
          users.map((u) => (
            <div key={u.id} className="card-surface p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-bold text-[#0E1713] break-words">{u.full_name}</p>
                  <p className="font-mono text-xs text-[#526058] break-all">{u.email}</p>
                </div>
                <StatusBadge value={u.status} />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="text-xs text-[#526058] flex items-center gap-2">
                  <span>Роль:</span>
                  <select
                    aria-label={`Мобильная роль ${u.email}`}
                    value={u.role}
                    onChange={(e) => {
                      setStepUpError(null);
                      setPendingAction({
                        type: "role",
                        user: u,
                        role: e.target.value as RoleCode,
                      });
                    }}
                    className="input-control text-xs py-1.5"
                  >
                    <option value="Client">Client</option>
                    <option value="Operator">Operator</option>
                    <option value="Compliance">Compliance</option>
                    <option value="Admin">Admin</option>
                  </select>
                </label>
                <span className="text-xs text-[#0E1713]">
                  2FA: {u.totp_enabled ? "Включена" : "Нет"}
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {u.status !== "ACTIVE" ? (
                  <button
                    type="button"
                    onClick={() => {
                      setStepUpError(null);
                      setPendingAction({ type: "status", user: u, status: "ACTIVE" });
                    }}
                    className="btn-touch border border-emerald-200 bg-emerald-50 px-3 text-xs font-semibold text-emerald-800"
                  >
                    Разблокировать доступ
                  </button>
                ) : (
                  u.id !== currentUser.id && (
                    <button
                      type="button"
                      onClick={() => {
                        setStepUpError(null);
                        setPendingAction({ type: "status", user: u, status: "DISABLED" });
                      }}
                      className="btn-touch border border-rose-200 bg-rose-50 px-3 text-xs font-semibold text-rose-800"
                    >
                      Отключить аккаунт
                    </button>
                  )
                )}
                <button
                  type="button"
                  onClick={() => void handleForceRevoke(u.id)}
                  className="btn-touch inline-flex items-center gap-1.5 border border-black/15 bg-white px-3 text-xs font-medium text-[#0E1713]"
                >
                  <span>Сбросить сессии</span>
                  <ShieldAlert className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))
        )}
      </section>

      <section className="card-surface hidden md:block">
        <div className="overflow-x-auto overflow-hidden rounded-[18px]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-black/8 bg-[#F3F4EE] text-xs uppercase tracking-wider text-[#526058]">
              <tr>
                <th className="px-4 py-3">Пользователь</th>
                <th className="px-4 py-3">Роль</th>
                <th className="px-4 py-3">Статус</th>
                <th className="px-4 py-3">2FA</th>
                <th className="px-4 py-3">Управление</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/6">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-[#526058]">
                    Загрузка реестра...
                  </td>
                </tr>
              ) : (
                users.map((u) => (
                  <tr key={u.id} className="hover:bg-[#F3F4EE]/60 transition-colors">
                    <td className="px-4 py-3">
                      <p className="font-bold text-[#0E1713]">{u.full_name}</p>
                      <p className="font-mono text-xs text-[#526058]">{u.email}</p>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        aria-label={`Роль пользователя ${u.email}`}
                        data-testid={`role-select-${u.email}`}
                        value={u.role}
                        onChange={(e) => {
                          setStepUpError(null);
                          setPendingAction({
                            type: "role",
                            user: u,
                            role: e.target.value as RoleCode,
                          });
                        }}
                        className="input-control text-xs py-1.5"
                      >
                        <option value="Client">Client</option>
                        <option value="Operator">Operator</option>
                        <option value="Compliance">Compliance</option>
                        <option value="Admin">Admin</option>
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={u.status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-[#0E1713]">
                      {u.totp_enabled ? "Включена" : "Нет"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2">
                        {u.status !== "ACTIVE" ? (
                          <button
                            type="button"
                            onClick={() => {
                              setStepUpError(null);
                              setPendingAction({ type: "status", user: u, status: "ACTIVE" });
                            }}
                            className="btn-touch border border-emerald-200 bg-emerald-50 px-3 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                          >
                            Разблокировать доступ
                          </button>
                        ) : (
                          u.id !== currentUser.id && (
                            <button
                              type="button"
                              onClick={() => {
                                setStepUpError(null);
                                setPendingAction({ type: "status", user: u, status: "DISABLED" });
                              }}
                              className="btn-touch border border-rose-200 bg-rose-50 px-3 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                            >
                              Отключить аккаунт
                            </button>
                          )
                        )}
                        <button
                          type="button"
                          onClick={() => void handleForceRevoke(u.id)}
                          className="btn-touch inline-flex items-center gap-1.5 border border-black/15 bg-white px-3 text-xs font-medium text-[#0E1713] hover:bg-stone-100"
                        >
                          <span>Сбросить сессии</span>
                          <ShieldAlert className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <StepUpModal
        open={pendingAction !== null}
        title="Подтверждение изменения прав"
        description={
          pendingAction?.type === "role"
            ? `Назначение роли ${pendingAction.role} пользователю ${pendingAction.user.email}.`
            : `Изменение статуса учётной записи ${pendingAction?.user.email ?? ""} на ${
                pendingAction?.type === "status" ? pendingAction.status : ""
              }.`
        }
        totpEnabled={currentUser.totp_enabled}
        busy={busy}
        errorMessage={stepUpError}
        onCancel={() => setPendingAction(null)}
        onConfirm={(creds) => void executeStepUpAction(creds)}
      />
    </div>
  );
}
