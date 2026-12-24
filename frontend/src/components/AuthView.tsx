import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  FlaskConical,
  KeyRound,
  Lock,
  Shield,
  ShieldCheck,
  Snowflake,
  Sparkles,
  UserPlus,
  X,
} from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { DemoRoleDescriptor, RoleCode, UserProfile } from "../types/api";
import { FestiveGarland, FestiveOrnament } from "./FestiveOverlay";

interface AuthViewProps {
  demoRoles: DemoRoleDescriptor[];
  festiveMode: boolean;
  onToggleFestive: () => void;
  onAuthenticated: (user: UserProfile) => void;
}

type AuthMode = "login" | "register" | "mfa";

interface PasswordRule {
  label: string;
  passed: boolean;
}

function evaluatePasswordRules(pw: string): PasswordRule[] {
  return [
    { label: "Длина 8–64 символа", passed: pw.length >= 8 && pw.length <= 64 },
    { label: "Заглавная буква", passed: /[A-ZА-ЯЁ]/.test(pw) },
    { label: "Строчная буква", passed: /[a-zа-яё]/.test(pw) },
    { label: "Минимум 1 цифра", passed: /\d/.test(pw) },
    { label: "Спецсимвол (!@#$...)", passed: /[!@#$%^&*()\-_=+[\]{}|;:,.<>?/~`]/.test(pw) },
  ];
}

const PILL_FEATURES = [
  "4 роли (Клиент / Оператор / ИБ / Админ)",
  "Защищённые Cookies + CSRF",
  "Код 2FA",
  "80 автотестов",
  "Покрытие 94%+",
  "Пример: Банк и Крипто",
];

export function AuthView({
  demoRoles,
  festiveMode,
  onToggleFestive,
  onAuthenticated,
}: AuthViewProps) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [pdnConsent, setPdnConsent] = useState(false);
  const [marketingConsent, setMarketingConsent] = useState(false);
  const [mfaCode, setMfaCode] = useState("");

  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [lockSeconds, setLockSeconds] = useState<number>(0);

  useEffect(() => {
    if (lockSeconds <= 0) return;
    const id = window.setInterval(() => {
      setLockSeconds((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [lockSeconds]);

  const rules = evaluatePasswordRules(password);
  const allRulesPassed = rules.every((r) => r.passed);

  function switchMode(next: AuthMode) {
    setMode(next);
    setErrorMsg(null);
    setInfoMsg(null);
  }

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const outcome = await api.login({ email: email.trim(), password });
      if (outcome.mfa_required) {
        setMode("mfa");
        setMfaCode("");
        return;
      }
      if (outcome.user) {
        onAuthenticated(outcome.user);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.status === 423) {
          setLockSeconds(err.retryAfterSeconds ?? 300);
          setErrorMsg("Учётная запись временно заблокирована после серии неверных попыток.");
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg("Сетевая ошибка при входе в систему.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleDemoRoleLogin(role: RoleCode) {
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const outcome = await api.demoLogin(role);
      if (outcome.user) {
        onAuthenticated(outcome.user);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось выполнить демо-вход.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setInfoMsg(null);
    if (!pdnConsent) {
      setErrorMsg("Для регистрации необходимо согласие на обработку персональных данных (152-ФЗ).");
      return;
    }
    if (!allRulesPassed) {
      setErrorMsg("Пароль не соответствует требованиям безопасности.");
      return;
    }
    setBusy(true);
    try {
      await api.register({
        email: email.trim(),
        full_name: fullName.trim(),
        password,
        pdn_consent: pdnConsent,
        marketing_consent: marketingConsent,
      });
      setMode("login");
      setInfoMsg("Аккаунт создан. Теперь войдите с указанным e-mail и паролем.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось завершить регистрацию.");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    try {
      const outcome = await api.verifyMfa(mfaCode.trim());
      if (outcome.user) {
        onAuthenticated(outcome.user);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Неверный код подтверждения.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F3F4EE] text-[#0E1713] overflow-x-hidden">
      <FestiveGarland active={festiveMode} />
      <div className="mx-auto max-w-6xl px-4 py-4 sm:px-6 lg:py-8 space-y-10">
        <header className="flex flex-wrap items-center justify-between gap-4 animate-reveal-up">
          <div className="relative flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635] shadow-sm">
              <Shield className="h-5 w-5" aria-hidden="true" />
            </div>
            <FestiveOrnament
              variant="wreath"
              alt="Новогодний венок"
              className="animate-wreath-swing -ml-5 -mt-5 h-7 w-7 z-20"
            />
            <div>
              <span className="text-lg font-extrabold tracking-tight text-[#0E1713]">AuthGate</span>
              <span className="ml-2 rounded-full border border-[#115E35]/20 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#115E35]">
                IAM + QA Lab
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              data-testid="festive-toggle"
              onClick={onToggleFestive}
              aria-pressed={festiveMode}
              className={`btn-touch inline-flex items-center gap-1.5 border px-3 text-xs font-semibold transition ${
                festiveMode
                  ? "border-[#115E35]/30 bg-[#E9F7D4] text-[#115E35]"
                  : "border-black/15 bg-white text-[#526058]"
              }`}
            >
              <Snowflake className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{festiveMode ? "Снег: вкл" : "Снег: выкл"}</span>
            </button>
            <span className="rounded-full bg-[#115E35] px-3.5 py-1.5 text-xs font-semibold text-white">
              МДК.02.01 · Тема 2
            </span>
            <span className="rounded-full border border-black/15 bg-white px-3.5 py-1.5 text-xs font-medium text-[#0E1713]">
              PyTest · Selenium · PostgreSQL
            </span>
          </div>
        </header>

        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-start">
          <div className="lg:col-span-6 space-y-6 animate-reveal-up stagger-1">
            <div className="space-y-3">
              <h1 className="text-3xl sm:text-4xl lg:text-[42px] font-bold tracking-tight leading-[1.12] text-[#0E1713]">
                Модуль входа, ролей и{" "}
                <span className="text-[#4D9E18]">проверки защиты</span>
              </h1>
              <p className="text-sm sm:text-base text-[#526058] max-w-xl">
                Курсовой проект: надёжный «замок» с разграничением прав (4 роли), автотесты
                взломов и живой пример работы на банковских и криптопереводах.
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              {PILL_FEATURES.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-[#0E1713]/20 bg-white/80 px-3 py-1 text-xs font-medium text-[#0E1713]"
                >
                  {tag}
                </span>
              ))}
            </div>

            <section className="card-surface p-6 sm:p-7 space-y-5">
              <FestiveOrnament
                variant="mittens"
                alt="Новогодние варежки и леденцы"
                className="absolute right-3 -top-7 h-14 w-14 sm:h-16 sm:w-16 z-20"
              />
              {mode !== "mfa" && (
                <div className="grid grid-cols-2 gap-1.5 rounded-full border border-black/8 bg-[#F3F4EE] p-1">
                  <button
                    type="button"
                    data-testid="tab-login"
                    onClick={() => switchMode("login")}
                    className={`btn-touch text-sm font-semibold transition ${
                      mode === "login"
                        ? "bg-[#0E1713] text-white shadow-sm"
                        : "text-[#526058] hover:text-[#0E1713]"
                    }`}
                  >
                    Вход
                  </button>
                  <button
                    type="button"
                    data-testid="tab-register"
                    onClick={() => switchMode("register")}
                    className={`btn-touch text-sm font-semibold transition ${
                      mode === "register"
                        ? "bg-[#0E1713] text-white shadow-sm"
                        : "text-[#526058] hover:text-[#0E1713]"
                    }`}
                  >
                    Регистрация
                  </button>
                </div>
              )}

              {infoMsg && (
                <div
                  role="status"
                  data-testid="auth-info"
                  className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
                >
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>{infoMsg}</span>
                </div>
              )}

              {lockSeconds > 0 && (
                <div
                  role="alert"
                  data-testid="lockout-banner"
                  className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
                >
                  <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <div>
                    <p className="font-semibold">Доступ временно ограничен (423 Locked)</p>
                    <p className="text-xs text-amber-800 font-mono mt-1">
                      Повторная попытка через {lockSeconds} сек.
                    </p>
                  </div>
                </div>
              )}

              {errorMsg && lockSeconds === 0 && (
                <div
                  role="alert"
                  data-testid="auth-error"
                  className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  <span>{errorMsg}</span>
                </div>
              )}

              {mode === "login" && (
                <form onSubmit={handleLogin} className="space-y-4">
                  <div>
                    <label
                      htmlFor="login-email"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      Рабочий или личный e-mail
                    </label>
                    <input
                      id="login-email"
                      data-testid="login-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="client@fingate.ru"
                      required
                      className="input-control w-full"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="login-password"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      Пароль
                    </label>
                    <input
                      id="login-password"
                      data-testid="login-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Введите пароль"
                      required
                      className="input-control w-full"
                    />
                  </div>
                  <div className="pt-1 flex flex-wrap items-center justify-between gap-3">
                    <button
                      type="submit"
                      disabled={busy}
                      data-testid="login-submit"
                      className="btn-touch btn-lime inline-flex items-center gap-2 px-6 text-sm disabled:opacity-50"
                    >
                      <span>{busy ? "Проверка..." : "Войти в систему"}</span>
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <span className="text-xs text-[#526058]">
                      Токены только в <code className="font-mono font-semibold">HttpOnly</code> cookie
                    </span>
                  </div>

                  {demoRoles.length > 0 && (
                    <div
                      className="mt-4 border-t border-black/8 pt-4 space-y-2.5"
                      data-testid="demo-quick-login-box"
                    >
                      <p className="text-xs font-semibold text-[#0E1713]">
                        Быстрый вход для защиты в 1 клик (без пароля):
                      </p>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {demoRoles.map((item) => (
                          <button
                            key={item.role}
                            type="button"
                            disabled={busy}
                            data-testid={`demo-login-${item.role}`}
                            onClick={() => void handleDemoRoleLogin(item.role)}
                            className="rounded-xl border border-[#115E35]/20 bg-[#F3F4EE] px-3 py-2 text-left transition hover:border-[#115E35] hover:bg-[#A3E635]/25 disabled:opacity-50"
                          >
                            <p className="text-xs font-bold text-[#0E1713]">{item.label}</p>
                            <p className="text-[11px] text-[#526058]">{item.hint}</p>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </form>
              )}

              {mode === "register" && (
                <form onSubmit={handleRegister} className="space-y-4" noValidate>
                  <div>
                    <label
                      htmlFor="reg-name"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      ФИО пользователя
                    </label>
                    <input
                      id="reg-name"
                      data-testid="reg-name"
                      type="text"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Коновалов Пётр Сергеевич"
                      required
                      className="input-control w-full"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="reg-email"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      E-mail
                    </label>
                    <input
                      id="reg-email"
                      data-testid="reg-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="user@fingate.ru"
                      required
                      className="input-control w-full"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="reg-password"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      Пароль доступа (BVA 8–64)
                    </label>
                    <input
                      id="reg-password"
                      data-testid="reg-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="От 8 до 64 символов"
                      required
                      className="input-control w-full"
                    />
                    <ul className="mt-3 grid grid-cols-1 gap-1.5 sm:grid-cols-2 text-xs" data-testid="password-rules">
                      {rules.map((rule) => (
                        <li
                          key={rule.label}
                          className={`flex items-center gap-2 ${
                            rule.passed ? "text-[#115E35] font-medium" : "text-[#526058]"
                          }`}
                        >
                          {rule.passed ? (
                            <Check className="h-3.5 w-3.5 text-[#4D9E18]" />
                          ) : (
                            <X className="h-3.5 w-3.5 text-stone-400" />
                          )}
                          <span>{rule.label}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="space-y-3 pt-1">
                    <label className="flex items-start gap-3 text-xs text-[#0E1713] cursor-pointer">
                      <input
                        type="checkbox"
                        data-testid="reg-pdn-consent"
                        checked={pdnConsent}
                        onChange={(e) => setPdnConsent(e.target.checked)}
                        className="mt-0.5 h-5 w-5 rounded border-stone-300 accent-[#115E35]"
                      />
                      <span>
                        Даю обязательное согласие на обработку персональных данных в соответствии с 152-ФЗ.
                      </span>
                    </label>
                    <label className="flex items-start gap-3 text-xs text-[#526058] cursor-pointer">
                      <input
                        type="checkbox"
                        data-testid="reg-marketing-consent"
                        checked={marketingConsent}
                        onChange={(e) => setMarketingConsent(e.target.checked)}
                        className="mt-0.5 h-5 w-5 rounded border-stone-300 accent-[#115E35]"
                      />
                      <span>
                        Согласен получать информационные уведомления (необязательно).
                      </span>
                    </label>
                  </div>

                  <div className="pt-1">
                    <button
                      type="submit"
                      disabled={busy}
                      data-testid="reg-submit"
                      className="btn-touch btn-lime inline-flex items-center gap-2 px-6 text-sm disabled:opacity-50"
                    >
                      <span>{busy ? "Создание..." : "Создать аккаунт"}</span>
                      <UserPlus className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </form>
              )}

              {mode === "mfa" && (
                <form onSubmit={handleVerifyMfa} className="space-y-4">
                  <p className="text-sm text-[#526058]">
                    Введите 6-значный TOTP-код из аутентификатора или одноразовый recovery-код.
                  </p>
                  <div>
                    <label
                      htmlFor="mfa-code"
                      className="mb-1.5 block text-sm font-medium text-[#0E1713]"
                    >
                      Код подтверждения 2FA
                    </label>
                    <input
                      id="mfa-code"
                      data-testid="mfa-code-input"
                      type="text"
                      value={mfaCode}
                      onChange={(e) => setMfaCode(e.target.value)}
                      placeholder="123456 или XXXX-XXXX"
                      required
                      className="input-control w-full font-mono tracking-wider"
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-3 pt-1">
                    <button
                      type="submit"
                      disabled={busy}
                      data-testid="mfa-submit"
                      className="btn-touch btn-lime inline-flex items-center gap-2 px-6 text-sm disabled:opacity-50"
                    >
                      <span>{busy ? "Проверка..." : "Подтвердить вход"}</span>
                      <KeyRound className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => switchMode("login")}
                      className="btn-touch border border-black/15 px-5 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
                    >
                      Отмена
                    </button>
                  </div>
                </form>
              )}
            </section>
          </div>

          <div className="lg:col-span-6 relative hidden md:flex items-center justify-center py-6 animate-reveal-up stagger-2">
            <div className="relative h-[430px] w-full max-w-[490px] flex items-center justify-center">
              <div className="animate-orbit-spin absolute inset-6 rounded-full border border-dashed border-[#115E35]/20" />
              <div className="absolute inset-16 rounded-full border border-[#65A30D]/20" />

              <div
                className="animate-float-slow absolute left-4 bottom-12 w-72 rounded-2xl p-5 text-white shadow-2xl"
                style={{
                  background: "linear-gradient(135deg, #0D3B26 0%, #166534 55%, #4D9E18 100%)",
                }}
              >
                <div className="flex items-center justify-between text-xs text-white/80">
                  <span className="font-semibold uppercase tracking-wider">SESSION TOKEN</span>
                  <ShieldCheck className="h-4 w-4 text-[#B4F142]" />
                </div>
                <p className="mt-5 font-mono text-sm tracking-widest text-white/95">
                  fg_access ·••· 900s TTL
                </p>
                <div className="mt-5 flex items-end justify-between">
                  <div>
                    <p className="text-[10px] uppercase tracking-wider text-white/65">Защита</p>
                    <p className="text-xs font-semibold">HttpOnly · Strict · Argon2id</p>
                  </div>
                  <span className="rounded-full bg-white/15 px-2.5 py-0.5 font-mono text-[10px]">
                    HS256
                  </span>
                </div>
              </div>

              <div
                className="animate-float-delayed absolute right-3 top-14 w-72 rounded-2xl p-5 text-[#0E1713] shadow-2xl border border-white/50"
                style={{
                  background: "linear-gradient(135deg, #98DF18 0%, #BAFA3B 60%, #D9F99D 100%)",
                }}
              >
                <div className="flex items-center justify-between text-xs font-semibold text-[#115E35]">
                  <span className="uppercase tracking-wider">QA COVERAGE ENGINE</span>
                  <FlaskConical className="h-4 w-4" />
                </div>
                <p className="mt-4 font-mono text-2xl font-extrabold tracking-tight">94.8% Branch</p>
                <div className="mt-4 flex items-center justify-between text-xs">
                  <span className="font-medium text-[#14532D]">23 Cases · 6 Scenarios</span>
                  <span className="rounded-full bg-[#0E1713] px-2.5 py-0.5 text-[10px] font-semibold text-[#A3E635]">
                    PyTest + Edge
                  </span>
                </div>
              </div>

              <div className="card-surface absolute left-8 top-4 px-4 py-3 shadow-lg flex items-center gap-3">
                <div className="flex items-end gap-1 h-7">
                  <span className="w-1.5 h-3 rounded-full bg-[#115E35]/40" />
                  <span className="w-1.5 h-5 rounded-full bg-[#115E35]/70" />
                  <span className="w-1.5 h-7 rounded-full bg-[#4D9E18]" />
                  <span className="w-1.5 h-4 rounded-full bg-[#A3E635]" />
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-[#526058]">Test Pyramid</p>
                  <p className="text-xs font-bold text-[#0E1713]">Unit · Int · E2E</p>
                </div>
              </div>

              <div className="card-surface animate-pulse-lime absolute right-8 bottom-6 px-3.5 py-2 shadow-lg flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#4D9E18]" />
                <span className="text-xs font-semibold text-[#0E1713]">
                  Step-Up · 2FA TOTP · BOLA
                </span>
              </div>
              <FestiveOrnament
                variant="wreath"
                alt="Новогодний венок с леденцами"
                className="animate-wreath-swing absolute right-2 -top-2 h-24 w-24 z-20"
              />
            </div>
          </div>
        </div>

        <section className="band-lime p-5 sm:p-8 animate-reveal-up stagger-3">
          <FestiveOrnament
            variant="mittens"
            alt="Новогодние варежки с леденцами"
            className="hidden sm:block absolute right-5 -top-8 h-18 w-18 z-20"
          />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-center">
            <div className="card-obsidian lg:col-span-5 p-6 space-y-4">
              <div className="flex items-center justify-between text-xs text-white/70">
                <span className="rounded-full border border-white/15 px-3 py-1">AuthGuard Spec</span>
                <Lock className="h-4 w-4 text-[#A3E635]" />
              </div>
              <div>
                <p className="text-xs text-white/60">Защищённый периметр + Демо SUT</p>
                <p className="mt-1 font-mono text-2xl sm:text-3xl font-bold text-white">
                  4 Роли · 13 Прав
                </p>
              </div>
              <div className="flex flex-wrap gap-2 pt-1 text-xs">
                <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1 text-white/90">
                  Client / Operator
                </span>
                <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1 text-white/90">
                  Compliance / Admin
                </span>
                <span className="rounded-full bg-[#A3E635] px-3 py-1 font-semibold text-[#0E1713]">
                  Bank & Crypto Demo
                </span>
              </div>
            </div>

            <div className="lg:col-span-7 space-y-4">
              <h2 className="text-2xl font-bold tracking-tight text-[#0E1713]">
                От требований авторизации к живому QA-протоколу и финтех-демо
              </h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
                <div className="rounded-2xl bg-white/55 p-3.5 border border-black/8">
                  <p className="font-bold text-[#0E1713]">1. Архитектура Auth</p>
                  <p className="mt-1 text-[#1E2E23]">
                    Матрица RBAC, TTL токенов, Argon2id, ротация сессий и аудит ИБ.
                  </p>
                </div>
                <div className="rounded-2xl bg-white/55 p-3.5 border border-black/8">
                  <p className="font-bold text-[#0E1713]">2. QA-наборы</p>
                  <p className="mt-1 text-[#1E2E23]">
                    EP/BVA датасеты, сценарии TS-01..06, JUnit XML, Allure и 94%+ покрытие.
                  </p>
                </div>
                <div className="rounded-2xl bg-white/55 p-3.5 border border-black/8">
                  <p className="font-bold text-[#0E1713]">3. Интеграция в SUT</p>
                  <p className="mt-1 text-[#1E2E23]">
                    Живая демонстрация Step-Up и BOLA на банковских и криптопереводах.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
