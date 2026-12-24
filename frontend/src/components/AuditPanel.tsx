import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert } from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { AuditLogItem } from "../types/api";
import { StatusBadge } from "./StatusBadge";

export function AuditPanel() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [outcomeFilter, setOutcomeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      setLogs(
        await api.listAuditLogs(outcomeFilter ? { outcome: outcomeFilter } : undefined),
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Нет доступа к журналу аудита.");
    } finally {
      setLoading(false);
    }
  }, [outcomeFilter]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="audit-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-[#0E1713]">Журнал аудита безопасности</h2>
            <p className="text-sm text-[#526058]">
              Неизменяемый поток событий входа, отказов доступа, Step-Up и компрометации токенов.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Фильтр по результату"
            value={outcomeFilter}
            onChange={(e) => setOutcomeFilter(e.target.value)}
            className="input-control text-sm"
          >
            <option value="">Все события</option>
            <option value="SUCCESS">Успех</option>
            <option value="FAILURE">Отказ</option>
            <option value="BLOCKED">Блокировка</option>
            <option value="ALERT">Инцидент ИБ</option>
          </select>
          <button
            type="button"
            onClick={() => void loadLogs()}
            className="btn-touch inline-flex items-center gap-2 border border-black/12 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
          >
            <span>Обновить журнал</span>
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {errorMsg && <p className="text-sm text-rose-700">{errorMsg}</p>}

      <section className="space-y-3 md:hidden" data-testid="audit-cards-mobile">
        {loading ? (
          <div className="card-surface p-6 text-center text-sm text-[#526058]">
            Загрузка событий...
          </div>
        ) : (
          logs.map((row) => (
            <div key={row.id} className="card-surface p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-bold text-[#0E1713] break-all">
                  {row.event_type}
                </span>
                <StatusBadge value={row.outcome} />
              </div>
              <p className="font-mono text-[#526058] break-all">
                IP: {row.ip_address} · Req: {row.request_id.slice(0, 12)}
              </p>
              <pre className="overflow-x-auto rounded-xl bg-[#F3F4EE] p-2.5 font-mono text-[11px] text-[#0E1713] whitespace-pre-wrap break-all">
                {JSON.stringify(row.details)}
              </pre>
            </div>
          ))
        )}
      </section>

      <section className="card-surface hidden md:block">
        <div className="overflow-x-auto overflow-hidden rounded-[18px]">
          <table className="w-full text-left text-xs" data-testid="audit-table">
            <thead className="border-b border-black/8 bg-[#F3F4EE] uppercase tracking-wider text-[#526058]">
              <tr>
                <th className="px-4 py-3">Событие</th>
                <th className="px-4 py-3">Итог</th>
                <th className="px-4 py-3">IP / Request ID</th>
                <th className="px-4 py-3">Детали</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/6">
              {loading ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-[#526058]">
                    Загрузка событий...
                  </td>
                </tr>
              ) : (
                logs.map((row) => (
                  <tr key={row.id} className="hover:bg-[#F3F4EE]/60 transition-colors">
                    <td className="px-4 py-3 font-mono font-bold text-[#0E1713]">
                      {row.event_type}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={row.outcome} />
                    </td>
                    <td className="px-4 py-3 font-mono text-[#526058]">
                      <div>{row.ip_address}</div>
                      <div className="text-[11px] text-stone-400">{row.request_id.slice(0, 12)}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[#0E1713]">
                      {JSON.stringify(row.details)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
