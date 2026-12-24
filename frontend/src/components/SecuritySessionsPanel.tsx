import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  KeyRound,
  Laptop,
  LogOut,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { MfaSetupBundle, SessionItem, UserProfile } from "../types/api";

interface SecuritySessionsPanelProps {
  user: UserProfile;
  onUserUpdated: () => Promise<void>;
  onLoggedOut: () => void;
}

export function SecuritySessionsPanel({
  user,
  onUserUpdated,
  onLoggedOut,
}: SecuritySessionsPanelProps) {
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [mfaBundle, setMfaBundle] = useState<MfaSetupBundle | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [disablePw, setDisablePw] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [busyMfa, setBusyMfa] = useState(false);

  const loadSessions = useCallback(async () => {
    setLoading(true);
    try {
      setSessions(await api.listSessions());
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Ошибка загрузки сессий.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  async function handleRevokeSession(id: string) {
    setErrorMsg(null);
    try {
      await api.revokeSession(id);
      await loadSessions();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось завершить сессию.");
    }
  }

  async function handleRevokeAll() {
    setErrorMsg(null);
    try {
      await api.revokeAllSessions();
      onLoggedOut();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Ошибка массового отзыва.");
    }
  }

  async function handleStartMfaSetup() {
    setBusyMfa(true);
    setErrorMsg(null);
    try {
      setMfaBundle(await api.setupMfa());
      setRecoveryCodes(null);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось начать настройку 2FA.");
    } finally {
      setBusyMfa(false);
    }
  }

  async function handleConfirmMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusyMfa(true);
    setErrorMsg(null);
    try {
      const res = await api.confirmMfa(totpCode.trim());
      setRecoveryCodes(res.recovery_codes);
      setMfaBundle(null);
      setTotpCode("");
      await onUserUpdated();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Неверный код 2FA.");
    } finally {
      setBusyMfa(false);
    }
  }

  async function handleDisableMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusyMfa(true);
    setErrorMsg(null);
    try {
      await api.disableMfa({ password: disablePw, code: disableCode.trim() });
      setDisablePw("");
      setDisableCode("");
      setRecoveryCodes(null);
      await onUserUpdated();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось отключить 2FA.");
    } finally {
      setBusyMfa(false);
    }
  }

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="security-panel">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <h2 className="text-xl font-bold text-[#0E1713]">
            Безопасность аккаунта и активные сессии
          </h2>
          <p className="text-sm text-[#526058]">
            Управление двухфакторной защитой (TOTP) и отзыв скомпрометированных устройств.
          </p>
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          data-testid="security-error"
          className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{errorMsg}</span>
        </div>
      )}

      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <KeyRound className="h-5 w-5 text-[#115E35]" />
            <div>
              <h3 className="text-base font-bold text-[#0E1713]">
                Двухфакторная аутентификация (TOTP)
              </h3>
              <p className="text-xs text-[#526058]">
                Статус:{" "}
                <span className="font-semibold text-[#115E35]">
                  {user.totp_enabled ? "Включена" : "Отключена"}
                </span>
              </p>
            </div>
          </div>
          {!user.totp_enabled && !mfaBundle && (
            <button
              type="button"
              disabled={busyMfa}
              onClick={() => void handleStartMfaSetup()}
              data-testid="mfa-start-setup"
              className="btn-touch btn-lime inline-flex items-center gap-2 px-5 text-sm"
            >
              <span>Подключить защиту 2FA</span>
              <ShieldCheck className="h-4 w-4" />
            </button>
          )}
        </div>

        {mfaBundle && (
          <div
            className="grid grid-cols-1 gap-6 border-t border-black/8 pt-4 md:grid-cols-2"
            data-testid="mfa-setup-box"
          >
            <div className="space-y-3">
              <div className="inline-block rounded-2xl border border-black/10 bg-white p-3 shadow-sm">
                <img
                  src={`data:image/svg+xml;utf8,${encodeURIComponent(mfaBundle.qr_svg)}`}
                  alt="QR-код для настройки 2FA"
                  className="h-40 w-40"
                />
              </div>
              <div className="text-xs text-[#526058]">
                Секретный ключ (Base32):
                <code
                  data-testid="mfa-secret-value"
                  className="mt-1 block rounded-xl border border-black/10 bg-[#F3F4EE] p-2.5 font-mono font-semibold text-[#115E35] select-all"
                >
                  {mfaBundle.secret}
                </code>
              </div>
            </div>
            <form onSubmit={handleConfirmMfa} className="space-y-4">
              <div>
                <label
                  htmlFor="mfa-confirm-input"
                  className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                >
                  Введите 6-значный код для подтверждения
                </label>
                <input
                  id="mfa-confirm-input"
                  data-testid="mfa-confirm-input"
                  type="text"
                  maxLength={6}
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  placeholder="123456"
                  required
                  className="input-control w-full font-mono tracking-widest"
                />
              </div>
              <div className="flex flex-wrap gap-3">
                <button
                  type="submit"
                  disabled={busyMfa}
                  data-testid="mfa-confirm-submit"
                  className="btn-touch btn-lime inline-flex items-center gap-2 px-5 text-sm"
                >
                  <span>Активировать 2FA</span>
                  <CheckCircle2 className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setMfaBundle(null)}
                  className="btn-touch border border-black/15 bg-white px-5 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
                >
                  Отмена
                </button>
              </div>
            </form>
          </div>
        )}

        {recoveryCodes && (
          <div
            className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 space-y-2"
            data-testid="recovery-codes-box"
          >
            <p className="text-sm font-bold text-emerald-900">
              Одноразовые резервные коды (сохраните их, повторный показ невозможен):
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {recoveryCodes.map((code) => (
                <code
                  key={code}
                  className="rounded-xl border border-emerald-200 bg-white px-2.5 py-1.5 text-center font-mono text-xs font-semibold text-[#115E35]"
                >
                  {code}
                </code>
              ))}
            </div>
          </div>
        )}

        {user.totp_enabled && (
          <form
            onSubmit={handleDisableMfa}
            className="grid grid-cols-1 gap-3 border-t border-black/8 pt-4 sm:grid-cols-3"
          >
            <input
              type="password"
              data-testid="mfa-disable-password"
              value={disablePw}
              onChange={(e) => setDisablePw(e.target.value)}
              placeholder="Текущий пароль"
              required
              className="input-control"
            />
            <input
              type="text"
              data-testid="mfa-disable-code"
              value={disableCode}
              onChange={(e) => setDisableCode(e.target.value)}
              placeholder="Код TOTP или recovery"
              required
              className="input-control font-mono"
            />
            <button
              type="submit"
              disabled={busyMfa}
              data-testid="mfa-disable-submit"
              className="btn-touch inline-flex items-center justify-center gap-2 border border-rose-200 bg-rose-50 px-4 text-sm font-semibold text-rose-800 hover:bg-rose-100"
            >
              <span>Отключить 2FA</span>
            </button>
          </form>
        )}
      </section>

      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <Laptop className="h-5 w-5 text-[#115E35]" />
            <h3 className="text-base font-bold text-[#0E1713]">Активные устройства</h3>
          </div>
          <button
            type="button"
            onClick={() => void handleRevokeAll()}
            data-testid="revoke-all-sessions"
            className="btn-touch inline-flex items-center gap-2 border border-rose-200 bg-rose-50 px-4 text-sm font-semibold text-rose-800 hover:bg-rose-100"
          >
            <span>Выйти со всех устройств</span>
            <LogOut className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2.5" data-testid="sessions-list">
          {loading ? (
            <p className="text-sm text-[#526058]">Загрузка сессий...</p>
          ) : (
            sessions.map((s) => (
              <div
                key={s.id}
                data-testid={`session-row-${s.id}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-black/8 bg-[#FAFBF7] p-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-[#0E1713] break-all">
                      {s.device_label}
                    </span>
                    {s.is_current && (
                      <span className="rounded-full bg-[#A3E635] px-2.5 py-0.5 text-[11px] font-bold uppercase text-[#0E1713]">
                        Текущая
                      </span>
                    )}
                  </div>
                  <p className="font-mono text-xs text-[#526058]">IP: {s.ip_address}</p>
                </div>
                {!s.is_current && (
                  <button
                    type="button"
                    onClick={() => void handleRevokeSession(s.id)}
                    data-testid={`revoke-session-${s.id}`}
                    className="btn-touch inline-flex items-center gap-1.5 border border-rose-200 bg-white px-4 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                  >
                    <span>Завершить сессию</span>
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
