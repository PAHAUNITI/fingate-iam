import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  FlaskConical,
  KeyRound,
  LogOut,
  Shield,
  ShieldCheck,
  Snowflake,
} from "lucide-react";
import { api } from "./api/client";
import { AuthPolicyPanel } from "./components/AuthPolicyPanel";
import { AuthView } from "./components/AuthView";
import { FestiveGarland, FestiveOrnament, SnowfallCanvas } from "./components/FestiveOverlay";
import { OperationsPanel } from "./components/OperationsPanel";
import { QaWorkbenchPanel } from "./components/QaWorkbenchPanel";
import { SecurityCenterPanel } from "./components/SecurityCenterPanel";
import { StatusBadge } from "./components/StatusBadge";
import type { DemoRoleDescriptor, RoleCode, UserProfile } from "./types/api";

type TabId = "policy" | "qa" | "security" | "operations";

export function App() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);
  const [activeTab, setActiveTab] = useState<TabId>("policy");
  const [demoRoles, setDemoRoles] = useState<DemoRoleDescriptor[]>([]);
  const [switchingRole, setSwitchingRole] = useState(false);
  const [festiveMode, setFestiveMode] = useState(true);

  useEffect(() => {
    document.body.classList.toggle("festive-mode", festiveMode);
    return () => {
      document.body.classList.remove("festive-mode");
    };
  }, [festiveMode]);

  const refreshProfile = useCallback(async () => {
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setBooting(false);
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
    void api
      .demoStatus()
      .then((res) => {
        if (res.enabled) setDemoRoles(res.roles);
      })
      .catch(() => setDemoRoles([]));
  }, [refreshProfile]);

  async function handleLogout() {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  }

  async function handleQuickSwitchRole(role: RoleCode) {
    setSwitchingRole(true);
    try {
      try {
        await api.logout();
      } catch {
        // Ignore stale session logout failure when switching demo role
      }
      const outcome = await api.demoLogin(role);
      if (outcome.user) {
        setUser(outcome.user);
        const canOps =
          outcome.user.permissions.includes("operations:create") ||
          outcome.user.permissions.includes("operations:read_all");
        if (activeTab === "operations" && !canOps) {
          setActiveTab("policy");
        }
      }
    } finally {
      setSwitchingRole(false);
    }
  }

  if (booting) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F3F4EE] text-sm font-medium text-[#526058]">
        Проверка защищённой сессии...
      </div>
    );
  }

  if (!user) {
    return (
      <>
        <SnowfallCanvas active={festiveMode} />
        <AuthView
          demoRoles={demoRoles}
          festiveMode={festiveMode}
          onToggleFestive={() => setFestiveMode((prev) => !prev)}
          onAuthenticated={(loggedInUser) => {
            setUser(loggedInUser);
            setActiveTab("policy");
          }}
        />
      </>
    );
  }

  const canSeeOperations =
    user.permissions.includes("operations:create") ||
    user.permissions.includes("operations:read_all");

  return (
    <div className="min-h-screen bg-[#F3F4EE] text-[#0E1713] overflow-x-clip">
      <SnowfallCanvas active={festiveMode} />
      <header className="sticky top-0 z-30 border-b border-black/8 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="relative flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635] shadow-sm">
              <Shield className="h-5 w-5" aria-hidden="true" />
            </div>
            <FestiveOrnament
              variant="wreath"
              alt="Новогодний венок"
              className="animate-wreath-swing -ml-5 -mt-5 h-7 w-7 z-20"
            />
            <div>
              <p className="text-sm font-extrabold tracking-tight text-[#0E1713]">
                AuthGate · Защита и тесты
              </p>
              <p className="text-xs text-[#526058]" data-testid="user-badge-info">
                {user.full_name} ·{" "}
                <span className="font-bold text-[#115E35]">{user.role}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              data-testid="festive-toggle"
              onClick={() => setFestiveMode((prev) => !prev)}
              aria-pressed={festiveMode}
              className={`btn-touch inline-flex items-center gap-1.5 border px-3 text-xs font-semibold transition ${
                festiveMode
                  ? "border-[#115E35]/30 bg-[#E9F7D4] text-[#115E35]"
                  : "border-black/15 bg-white text-[#526058]"
              }`}
              title="Включить или выключить новогоднее оформление"
            >
              <Snowflake className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">{festiveMode ? "Снег: вкл" : "Снег: выкл"}</span>
            </button>
            {demoRoles.length > 0 && (
              <label className="inline-flex items-center gap-2 rounded-full border border-[#115E35]/20 bg-[#F3F4EE] px-3 py-1.5 text-xs font-medium text-[#0E1713]">
                <span className="hidden sm:inline text-[#526058]">Демо-роль:</span>
                <select
                  aria-label="Быстрая смена демо-роли"
                  data-testid="demo-role-switcher"
                  value={user.role}
                  disabled={switchingRole}
                  onChange={(e) => void handleQuickSwitchRole(e.target.value as RoleCode)}
                  className="bg-transparent font-bold text-[#115E35] focus:outline-none cursor-pointer"
                >
                  {demoRoles.map((item) => (
                    <option key={item.role} value={item.role}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <StatusBadge value={user.status} />
            <button
              type="button"
              onClick={() => void handleLogout()}
              data-testid="logout-button"
              className="btn-touch inline-flex items-center gap-2 border border-black/15 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
            >
              <span>Выйти</span>
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        <nav
          className={`mx-auto flex max-w-6xl flex-wrap px-4 pt-1.5 sm:px-6 ${
            festiveMode ? "gap-x-2 gap-y-2.5 pb-3.5" : "gap-1.5 pb-2.5"
          }`}
          aria-label="Разделы защиты"
        >
          <button
            type="button"
            data-testid="nav-policy"
            data-active={activeTab === "policy"}
            onClick={() => setActiveTab("policy")}
            className={`nav-tab-festive inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3.5 text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
              activeTab === "policy"
                ? "bg-[#0E1713] text-white shadow-sm"
                : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
            }`}
          >
            <KeyRound className="h-4 w-4 shrink-0" />
            <span>1. Вход и роли</span>
          </button>

          <button
            type="button"
            data-testid="nav-qa"
            data-active={activeTab === "qa"}
            onClick={() => setActiveTab("qa")}
            className={`nav-tab-festive inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3.5 text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
              activeTab === "qa"
                ? "bg-[#A3E635] text-[#0E1713] shadow-sm"
                : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
            }`}
          >
            <FlaskConical className="h-4 w-4 shrink-0" />
            <span>2. Тесты и покрытие</span>
          </button>

          <button
            type="button"
            data-testid="nav-security"
            data-active={activeTab === "security"}
            onClick={() => setActiveTab("security")}
            className={`nav-tab-festive inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3.5 text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
              activeTab === "security"
                ? "bg-[#0E1713] text-white shadow-sm"
                : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
            }`}
          >
            <ShieldCheck className="h-4 w-4 shrink-0" />
            <span>3. Безопасность ИБ</span>
          </button>

          {canSeeOperations && (
            <button
              type="button"
              data-testid="nav-operations"
              data-active={activeTab === "operations"}
              onClick={() => setActiveTab("operations")}
              className={`nav-tab-festive inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3.5 text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
                activeTab === "operations"
                  ? "bg-[#115E35] text-white shadow-sm"
                  : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
              }`}
            >
              <Activity className="h-4 w-4 shrink-0" />
              <span>4. Пример: Банк и Крипто</span>
            </button>
          )}
        </nav>
        <FestiveGarland active={festiveMode} placement="header-edge" />
      </header>

      <main className={`mx-auto max-w-6xl px-4 pb-6 sm:px-6 ${festiveMode ? "pt-7 sm:pt-8" : "pt-4 sm:pt-6"}`}>
        {activeTab === "policy" && <AuthPolicyPanel />}
        {activeTab === "qa" && <QaWorkbenchPanel />}
        {activeTab === "security" && (
          <SecurityCenterPanel
            user={user}
            onUserUpdated={refreshProfile}
            onLoggedOut={() => setUser(null)}
          />
        )}
        {activeTab === "operations" && canSeeOperations && <OperationsPanel user={user} />}
      </main>
    </div>
  );
}
export default App;
