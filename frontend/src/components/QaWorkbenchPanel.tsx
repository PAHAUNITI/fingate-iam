import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  FileCode2,
  FlaskConical,
  Layers,
  Play,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { api, ApiClientError } from "../api/client";
import { FestiveOrnament } from "./FestiveOverlay";
import type {
  CurrencyCode,
  EvaluatePolicyResult,
  QaOverview,
  RoleCode,
  TransferRail,
} from "../types/api";

type QaSubTab = "scenarios" | "cases" | "datasets";

export function QaWorkbenchPanel() {
  const [overview, setOverview] = useState<QaOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<QaSubTab>("scenarios");
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("password_bva");

  const [simMode, setSimMode] = useState<"password" | "rbac" | "step_up">("password");
  const [simPassword, setSimPassword] = useState("Aa1!aaaa");
  const [simRole, setSimRole] = useState<RoleCode>("Compliance");
  const [simPermission, setSimPermission] = useState("audit:read");
  const [simRail, setSimRail] = useState<TransferRail>("CRYPTO");
  const [simCurrency, setSimCurrency] = useState<CurrencyCode>("BTC");
  const [simAmount, setSimAmount] = useState("0.0100");
  const [evalResult, setEvalResult] = useState<EvaluatePolicyResult | null>(null);
  const [evalBusy, setEvalBusy] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await api.qaOverview();
      setOverview(data);
      if (data.datasets.length > 0) {
        const firstId = data.datasets[0]?.id ?? "password_bva";
        setSelectedDatasetId((prev) =>
          data.datasets.some((d) => d.id === prev) ? prev : firstId,
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось загрузить QA-стенд.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  async function runEvaluation(e?: React.FormEvent) {
    if (e) e.preventDefault();
    setEvalBusy(true);
    setErrorMsg(null);
    try {
      const result = await api.qaEvaluate({
        mode: simMode,
        password: simMode === "password" ? simPassword : undefined,
        role: simMode === "rbac" ? simRole : undefined,
        permission: simMode === "rbac" ? simPermission : undefined,
        transfer_rail: simMode === "step_up" ? simRail : undefined,
        currency: simMode === "step_up" ? simCurrency : undefined,
        amount: simMode === "step_up" ? simAmount : undefined,
      });
      setEvalResult(result);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Ошибка проверки политики.");
    } finally {
      setEvalBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="card-surface p-6 text-sm text-[#526058]" data-testid="qa-panel">
        Загрузка сценариев, тест-кейсов и наборов данных...
      </div>
    );
  }

  if (!overview) {
    return (
      <div
        role="alert"
        className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
        <span>{errorMsg ?? "QA-данные недоступны."}</span>
      </div>
    );
  }

  const activeDataset =
    overview.datasets.find((d) => d.id === selectedDatasetId) ?? overview.datasets[0];

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="qa-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
            <FlaskConical className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-[#0E1713]">
              2. Тесты и покрытие: доказательство надёжности
            </h2>
            <p className="text-sm text-[#526058]">
              Какие проверки мы спроектировали для защиты входа, ролей и токенов — и их живой результат.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadOverview()}
          className="btn-touch inline-flex items-center gap-2 border border-black/12 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
        >
          <span>Обновить метрики</span>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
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

      <section className="band-lime p-5 sm:p-6">
        <FestiveOrnament
          variant="wreath"
          alt="Новогодний венок"
          className="hidden sm:block animate-wreath-swing absolute right-4 -top-7 h-16 w-16 z-20"
        />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-center">
          <div className="card-obsidian lg:col-span-5 p-5 space-y-4">
            <div className="flex items-center justify-between text-xs text-white/70">
              <span>Протокол PyTest + Selenium Edge</span>
              <span className="rounded-full bg-[#A3E635] px-2.5 py-0.5 font-bold text-[#0E1713]">
                Topic 2
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <p className="text-[11px] uppercase tracking-wider text-white/60">Покрытие ветвей</p>
                <p className="font-mono text-2xl font-bold text-[#A3E635]">
                  {overview.metrics.observed_coverage_pct !== null
                    ? `${overview.metrics.observed_coverage_pct}%`
                    : `≥${overview.metrics.target_coverage_pct}%`}
                </p>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wider text-white/60">Автотесты</p>
                <p className="font-mono text-2xl font-bold text-white">
                  {overview.metrics.observed_tests_total !== null
                    ? `${overview.metrics.observed_tests_passed}/${overview.metrics.observed_tests_total}`
                    : `${overview.metrics.total_cases} кейсов`}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 text-[11px]">
              <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1">
                Сценарии: {overview.metrics.total_scenarios}
              </span>
              <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1">
                Наборы: {overview.metrics.total_dataset_rows} строк
              </span>
              <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1">
                {overview.metrics.junit_xml_available ? "JUnit XML ✓" : "JUnit CLI"}
              </span>
              <span className="rounded-full border border-white/15 bg-white/8 px-3 py-1">
                {overview.metrics.allure_report_available ? "Allure ✓" : "Allure CLI"}
              </span>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-3">
            <div className="rounded-2xl bg-white/75 border border-black/8 p-3.5 text-xs text-[#0E1713]">
              <p className="font-bold">О чём этот экран простыми словами:</p>
              <p className="mt-1 text-[#1E2E23]">
                Автотесты в PyTest и Selenium сами проверяют слабые пароли, взлом ролей,
                подделку токенов и блокировку после 5 ошибок. В таблице ниже видно 5 слоёв защиты.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {overview.integration_points.map((pt) => (
                <div
                  key={pt.layer}
                  className="rounded-2xl bg-white/65 border border-black/8 p-3 text-xs space-y-1"
                >
                  <p className="font-bold text-[#0E1713]">{pt.layer}</p>
                  <p className="font-mono text-[11px] font-medium text-[#115E35]">{pt.component}</p>
                  <p className="text-[#1E2E23]">{pt.protects}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="card-surface p-5 sm:p-6 space-y-4" data-testid="qa-simulator">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-[#115E35]" />
            <h3 className="text-base font-bold text-[#0E1713]">
              Интерактивная проверка политик (Live Policy Evaluator)
            </h3>
          </div>
          <div className="flex flex-wrap gap-1.5 rounded-full bg-[#F3F4EE] p-1 border border-black/8">
            {(
              [
                ["password", "Пароль (BVA/EP)"],
                ["rbac", "Матрица RBAC"],
                ["step_up", "Step-Up (Банк/Крипто)"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                data-testid={`sim-mode-${id}`}
                onClick={() => {
                  setSimMode(id);
                  setEvalResult(null);
                }}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  simMode === id
                    ? "bg-[#0E1713] text-white"
                    : "text-[#526058] hover:text-[#0E1713]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={runEvaluation} className="grid grid-cols-1 gap-4 md:grid-cols-4 md:items-end">
          {simMode === "password" && (
            <>
              <div className="md:col-span-3 space-y-2">
                <label htmlFor="qa-pw-input" className="block text-xs font-medium text-[#526058]">
                  Тестовый пароль (проверка реального PasswordPolicy)
                </label>
                <input
                  id="qa-pw-input"
                  data-testid="qa-sim-password-input"
                  type="text"
                  value={simPassword}
                  onChange={(e) => setSimPassword(e.target.value)}
                  className="input-control w-full font-mono"
                />
                <div className="flex flex-wrap gap-1.5">
                  {[
                    ["7 симв. (Fail)", "Aa1!aaa"],
                    ["8 симв. (Min)", "Aa1!aaaa"],
                    ["Словарь (Fail)", "Password1!"],
                  ].map(([label, sample]) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setSimPassword(sample ?? "")}
                      className="rounded-full border border-black/15 bg-[#F3F4EE] px-2.5 py-1 text-[11px] font-medium text-[#0E1713] hover:bg-[#A3E635]/40"
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            </>
          )}

          {simMode === "rbac" && (
            <>
              <div>
                <label htmlFor="qa-role" className="mb-1 block text-xs font-medium text-[#526058]">
                  Роль
                </label>
                <select
                  id="qa-role"
                  value={simRole}
                  onChange={(e) => setSimRole(e.target.value as RoleCode)}
                  className="input-control w-full"
                >
                  <option value="Client">Client</option>
                  <option value="Operator">Operator</option>
                  <option value="Compliance">Compliance</option>
                  <option value="Admin">Admin</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label htmlFor="qa-perm" className="mb-1 block text-xs font-medium text-[#526058]">
                  Проверяемое право
                </label>
                <select
                  id="qa-perm"
                  value={simPermission}
                  onChange={(e) => setSimPermission(e.target.value)}
                  className="input-control w-full font-mono text-xs"
                >
                  {[
                    "operations:create",
                    "operations:read_own",
                    "operations:read_all",
                    "operations:review_standard",
                    "operations:review_flagged",
                    "audit:read",
                    "users:manage",
                    "roles:assign",
                  ].map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
            </>
          )}

          {simMode === "step_up" && (
            <>
              <div>
                <label htmlFor="qa-rail" className="mb-1 block text-xs font-medium text-[#526058]">
                  Канал
                </label>
                <select
                  id="qa-rail"
                  value={simRail}
                  onChange={(e) => {
                    const next = e.target.value as TransferRail;
                    setSimRail(next);
                    setSimCurrency(next === "CRYPTO" ? "BTC" : "RUB");
                    setSimAmount(next === "CRYPTO" ? "0.0100" : "50000.00");
                  }}
                  className="input-control w-full"
                >
                  <option value="BANK">BANK</option>
                  <option value="CRYPTO">CRYPTO</option>
                </select>
              </div>
              <div>
                <label htmlFor="qa-cur" className="mb-1 block text-xs font-medium text-[#526058]">
                  Валюта / Актив
                </label>
                <select
                  id="qa-cur"
                  value={simCurrency}
                  onChange={(e) => setSimCurrency(e.target.value as CurrencyCode)}
                  className="input-control w-full font-mono"
                >
                  {simRail === "BANK" ? (
                    <>
                      <option value="RUB">RUB</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </>
                  ) : (
                    <>
                      <option value="BTC">BTC</option>
                      <option value="ETH">ETH</option>
                      <option value="USDT">USDT</option>
                    </>
                  )}
                </select>
              </div>
              <div>
                <label htmlFor="qa-amt" className="mb-1 block text-xs font-medium text-[#526058]">
                  Сумма
                </label>
                <input
                  id="qa-amt"
                  type="number"
                  step="0.0001"
                  value={simAmount}
                  onChange={(e) => setSimAmount(e.target.value)}
                  className="input-control w-full font-mono"
                />
              </div>
            </>
          )}

          <div>
            <button
              type="submit"
              disabled={evalBusy}
              data-testid="qa-eval-submit"
              className="btn-touch btn-lime w-full inline-flex items-center justify-center gap-2 px-5 text-sm disabled:opacity-50"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              <span>{evalBusy ? "Расчёт..." : "Проверить правило"}</span>
            </button>
          </div>
        </form>

        {evalResult && (
          <div
            data-testid="qa-eval-result"
            className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4 text-sm animate-reveal-up ${
              evalResult.passed
                ? "border-emerald-200 bg-emerald-50 text-emerald-950"
                : "border-rose-200 bg-rose-50 text-rose-950"
            }`}
          >
            <div className="flex items-center gap-2.5">
              {evalResult.passed ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
              ) : (
                <XCircle className="h-5 w-5 shrink-0 text-rose-600" />
              )}
              <span className="font-semibold">{evalResult.summary}</span>
            </div>
            <code className="rounded-lg bg-white/80 px-2.5 py-1 font-mono text-xs text-[#0E1713]">
              {JSON.stringify(evalResult.details)}
            </code>
          </div>
        )}
      </section>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["scenarios", `Сквозные сценарии (${overview.scenarios.length})`],
            ["cases", `Реестр тест-кейсов (${overview.test_cases.length})`],
            ["datasets", `Data-Driven наборы (${overview.datasets.length})`],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            data-testid={`qa-subtab-${id}`}
            onClick={() => setSubTab(id)}
            className={`btn-touch inline-flex items-center gap-2 px-4 text-xs sm:text-sm font-semibold border transition ${
              subTab === id
                ? "border-[#0E1713] bg-[#0E1713] text-white"
                : "border-black/12 bg-white text-[#526058] hover:text-[#0E1713]"
            }`}
          >
            {id === "datasets" ? (
              <Database className="h-4 w-4" />
            ) : (
              <FileCode2 className="h-4 w-4" />
            )}
            <span>{label}</span>
          </button>
        ))}
      </div>

      {subTab === "scenarios" && (
        <section className="grid grid-cols-1 gap-4 md:grid-cols-2" data-testid="qa-scenarios-grid">
          {overview.scenarios.map((sc) => (
            <div key={sc.id} className="card-surface card-interactive p-5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full bg-[#115E35] px-3 py-0.5 font-mono text-xs font-bold text-[#A3E635]">
                  {sc.id}
                </span>
                <span className="text-xs font-medium text-[#526058]">{sc.actor}</span>
              </div>
              <h4 className="font-bold text-[#0E1713]">{sc.title}</h4>
              <p className="text-xs text-[#526058]">{sc.summary}</p>
              <p className="rounded-xl bg-[#F3F4EE] px-3 py-1.5 font-mono text-[11px] text-[#115E35]">
                {sc.integration_points}
              </p>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {sc.linked_cases.map((tc) => (
                  <span
                    key={tc}
                    className="rounded-full border border-black/10 px-2 py-0.5 font-mono text-[11px] text-[#0E1713]"
                  >
                    {tc}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </section>
      )}

      {subTab === "cases" && (
        <section className="card-surface" data-testid="qa-cases-table">
          <div className="overflow-x-auto overflow-hidden rounded-[18px]">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-black/8 bg-[#F3F4EE] uppercase tracking-wider text-[#526058]">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Требование</th>
                  <th className="px-4 py-3">Техника тест-дизайна</th>
                  <th className="px-4 py-3">Уровень</th>
                  <th className="px-4 py-3">Описание</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/6">
                {overview.test_cases.map((tc) => (
                  <tr key={tc.id} className="hover:bg-[#F3F4EE]/60">
                    <td className="px-4 py-2.5 font-mono font-bold text-[#115E35] whitespace-nowrap">
                      {tc.id}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[#526058] whitespace-nowrap">
                      {tc.requirement_id}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="inline-block whitespace-nowrap rounded-full bg-[#A3E635]/28 px-2.5 py-0.5 font-semibold text-[#143D16]">
                        {tc.technique}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[#526058] whitespace-nowrap">
                      {tc.level}
                    </td>
                    <td className="px-4 py-2.5 text-[#0E1713]">{tc.title}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {subTab === "datasets" && activeDataset && (
        <section className="space-y-4" data-testid="qa-datasets-view">
          <div className="flex flex-wrap gap-2">
            {overview.datasets.map((ds) => (
              <button
                key={ds.id}
                type="button"
                onClick={() => setSelectedDatasetId(ds.id)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition ${
                  activeDataset.id === ds.id
                    ? "border-[#115E35] bg-[#115E35] text-white"
                    : "border-black/12 bg-white text-[#526058] hover:text-[#0E1713]"
                }`}
              >
                {ds.filename} ({ds.cases_count})
              </button>
            ))}
          </div>

          <div className="card-surface">
            <div className="overflow-hidden rounded-[18px]">
              <div className="border-b border-black/8 bg-[#FAFBF7] px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h4 className="font-bold text-sm text-[#0E1713]">{activeDataset.title}</h4>
                <p className="text-xs text-[#526058]">Техника: {activeDataset.technique}</p>
              </div>
              <code className="rounded-full bg-[#F3F4EE] px-3 py-1 font-mono text-xs text-[#115E35]">
                {activeDataset.filename}
              </code>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-black/8 bg-[#F3F4EE] uppercase tracking-wider text-[#526058]">
                  <tr>
                    <th className="px-4 py-2.5">ID</th>
                    <th className="px-4 py-2.5">Класс / Группа</th>
                    <th className="px-4 py-2.5">Входное значение</th>
                    <th className="px-4 py-2.5">Ожидаемый результат</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-black/6">
                  {activeDataset.preview_rows.map((row, idx) => (
                    <tr key={`${String(row.id ?? idx)}`} className="hover:bg-[#F3F4EE]/60">
                      <td className="px-4 py-2 font-mono font-bold text-[#115E35]">
                        {String(row.id ?? "")}
                      </td>
                      <td className="px-4 py-2 text-[#526058]">{String(row.group ?? "")}</td>
                      <td className="px-4 py-2 font-mono text-[#0E1713] break-all">
                        {String(row.sample ?? "")}
                      </td>
                      <td className="px-4 py-2 font-mono font-semibold text-[#115E35]">
                        {String(row.expected ?? "")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
