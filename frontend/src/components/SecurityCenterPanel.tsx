import { useState } from "react";
import { Shield, ShieldAlert, ShieldCheck, UserCog } from "lucide-react";
import type { UserProfile } from "../types/api";
import { AdminUsersPanel } from "./AdminUsersPanel";
import { AuditPanel } from "./AuditPanel";
import { SecuritySessionsPanel } from "./SecuritySessionsPanel";

interface SecurityCenterPanelProps {
  user: UserProfile;
  onUserUpdated: () => Promise<void>;
  onLoggedOut: () => void;
}

type SecuritySubTab = "sessions" | "audit" | "admin";

export function SecurityCenterPanel({
  user,
  onUserUpdated,
  onLoggedOut,
}: SecurityCenterPanelProps) {
  const [subTab, setSubTab] = useState<SecuritySubTab>("sessions");

  const canSeeAudit = user.permissions.includes("audit:read");
  const canSeeAdmin = user.permissions.includes("users:read");
  const showSubNav = canSeeAudit || canSeeAdmin;

  const activeSubTab: SecuritySubTab =
    (subTab === "audit" && !canSeeAudit) || (subTab === "admin" && !canSeeAdmin)
      ? "sessions"
      : subTab;

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="security-center-panel">
      {showSubNav && (
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-black/8 bg-white p-2 shadow-sm">
          <button
            type="button"
            data-testid="subtab-sessions"
            onClick={() => setSubTab("sessions")}
            className={`btn-touch inline-flex items-center gap-2 px-4 text-xs sm:text-sm font-semibold transition ${
              activeSubTab === "sessions"
                ? "bg-[#0E1713] text-white"
                : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
            }`}
          >
            <ShieldCheck className="h-4 w-4 shrink-0" />
            <span>Мои устройства и 2FA</span>
          </button>

          {canSeeAudit && (
            <button
              type="button"
              data-testid="subtab-audit"
              onClick={() => setSubTab("audit")}
              className={`btn-touch inline-flex items-center gap-2 px-4 text-xs sm:text-sm font-semibold transition ${
                activeSubTab === "audit"
                  ? "bg-[#0E1713] text-white"
                  : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
              }`}
            >
              <ShieldAlert className="h-4 w-4 shrink-0" />
              <span>Журнал безопасности</span>
            </button>
          )}

          {canSeeAdmin && (
            <button
              type="button"
              data-testid="subtab-admin"
              onClick={() => setSubTab("admin")}
              className={`btn-touch inline-flex items-center gap-2 px-4 text-xs sm:text-sm font-semibold transition ${
                activeSubTab === "admin"
                  ? "bg-[#0E1713] text-white"
                  : "text-[#526058] hover:bg-stone-100 hover:text-[#0E1713]"
              }`}
            >
              <UserCog className="h-4 w-4 shrink-0" />
              <span>Роли пользователей</span>
            </button>
          )}

          <span className="ml-auto hidden sm:inline-flex items-center gap-1.5 px-3 text-xs text-[#526058]">
            <Shield className="h-3.5 w-3.5 text-[#115E35]" />
            <span>Вся история входов защищена от удаления</span>
          </span>
        </div>
      )}

      {activeSubTab === "sessions" && (
        <SecuritySessionsPanel
          user={user}
          onUserUpdated={onUserUpdated}
          onLoggedOut={onLoggedOut}
        />
      )}
      {activeSubTab === "audit" && canSeeAudit && <AuditPanel />}
      {activeSubTab === "admin" && canSeeAdmin && <AdminUsersPanel currentUser={user} />}
    </div>
  );
}
