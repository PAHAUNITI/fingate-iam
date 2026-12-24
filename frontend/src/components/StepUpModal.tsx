import { useState } from "react";
import { AlertTriangle, ShieldCheck, X } from "lucide-react";

interface StepUpModalProps {
  open: boolean;
  title: string;
  description: string;
  totpEnabled: boolean;
  busy: boolean;
  errorMessage: string | null;
  onCancel: () => void;
  onConfirm: (creds: { password?: string; totpCode?: string }) => void;
}

export function StepUpModal({
  open,
  title,
  description,
  totpEnabled,
  busy,
  errorMessage,
  onCancel,
  onConfirm,
}: StepUpModalProps) {
  const [method, setMethod] = useState<"password" | "totp">(totpEnabled ? "totp" : "password");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");

  if (!open) return null;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (method === "totp") {
      onConfirm({ totpCode: totpCode.trim() });
    } else {
      onConfirm({ password });
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0E1713]/55 p-4 backdrop-blur-sm animate-reveal-up"
      role="dialog"
      aria-modal="true"
      data-testid="step-up-modal"
    >
      <div className="w-full max-w-md rounded-3xl border border-black/10 bg-white p-6 shadow-2xl">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#A3E635]/30 text-[#115E35]">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="text-lg font-bold text-[#0E1713]">{title}</h3>
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="btn-touch flex h-11 w-11 items-center justify-center text-stone-500 hover:bg-stone-100 hover:text-[#0E1713]"
            aria-label="Закрыть окно"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mb-4 text-sm text-[#526058]">{description}</p>

        {totpEnabled && (
          <div className="mb-4 flex gap-1.5 rounded-full bg-[#F3F4EE] p-1 border border-black/8">
            <button
              type="button"
              onClick={() => setMethod("totp")}
              className={`flex-1 rounded-full px-3 py-2 text-xs font-semibold transition ${
                method === "totp"
                  ? "bg-[#0E1713] text-white shadow-sm"
                  : "text-[#526058] hover:text-[#0E1713]"
              }`}
            >
              Код 2FA (TOTP)
            </button>
            <button
              type="button"
              onClick={() => setMethod("password")}
              className={`flex-1 rounded-full px-3 py-2 text-xs font-semibold transition ${
                method === "password"
                  ? "bg-[#0E1713] text-white shadow-sm"
                  : "text-[#526058] hover:text-[#0E1713]"
              }`}
            >
              Текущий пароль
            </button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {method === "totp" && totpEnabled ? (
            <div>
              <label
                htmlFor="step-up-totp"
                className="mb-1.5 block text-sm font-medium text-[#0E1713]"
              >
                6-значный код из аутентификатора
              </label>
              <input
                id="step-up-totp"
                data-testid="step-up-totp-input"
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="123456"
                required
                className="input-control w-full font-mono tracking-widest"
              />
            </div>
          ) : (
            <div>
              <label
                htmlFor="step-up-password"
                className="mb-1.5 block text-sm font-medium text-[#0E1713]"
              >
                Текущий пароль аккаунта
              </label>
              <input
                id="step-up-password"
                data-testid="step-up-password-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Введите пароль"
                required
                className="input-control w-full"
              />
            </div>
          )}

          {errorMessage && (
            <div
              role="alert"
              data-testid="step-up-error"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
              <span>{errorMessage}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onCancel}
              data-testid="step-up-cancel"
              className="btn-touch border border-black/15 bg-white px-5 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
            >
              Отмена
            </button>
            <button
              type="submit"
              disabled={busy}
              data-testid="step-up-confirm"
              className="btn-touch btn-lime inline-flex items-center gap-2 px-5 text-sm disabled:opacity-50"
            >
              <span>{busy ? "Проверка..." : "Подтвердить действие"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
