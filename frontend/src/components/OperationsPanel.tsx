import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  Bitcoin,
  CheckCircle2,
  Landmark,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { api, ApiClientError } from "../api/client";
import type { CurrencyCode, OperationItem, TransferRail, UserProfile } from "../types/api";
import { FestiveOrnament } from "./FestiveOverlay";
import { StatusBadge } from "./StatusBadge";
import { StepUpModal } from "./StepUpModal";

interface OperationsPanelProps {
  user: UserProfile;
}

const BANK_STEP_UP_THRESHOLD = 50000;
const CRYPTO_STEP_UP_THRESHOLDS: Record<string, number> = {
  USDT: 500,
  ETH: 0.25,
  BTC: 0.01,
};

function resolveThreshold(rail: TransferRail, currency: CurrencyCode): number {
  if (rail === "CRYPTO") {
    return CRYPTO_STEP_UP_THRESHOLDS[currency] ?? 500;
  }
  return BANK_STEP_UP_THRESHOLD;
}

export function OperationsPanel({ user }: OperationsPanelProps) {
  const [operations, setOperations] = useState<OperationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [rail, setRail] = useState<TransferRail>("BANK");
  const [recipient, setRecipient] = useState("40817810000000001234");
  const [amount, setAmount] = useState("15000.00");
  const [currency, setCurrency] = useState<CurrencyCode>("RUB");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);

  const [stepUpOpen, setStepUpOpen] = useState(false);
  const [stepUpError, setStepUpError] = useState<string | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);

  const canCreate = user.permissions.includes("operations:create");
  const canReviewStd = user.permissions.includes("operations:review_standard");
  const canReviewAml = user.permissions.includes("operations:review_flagged");

  const loadOperations = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      setOperations(await api.listOperations());
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось загрузить операции.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOperations();
  }, [loadOperations]);

  function handleRailSwitch(nextRail: TransferRail) {
    setRail(nextRail);
    setErrorMsg(null);
    if (nextRail === "BANK") {
      setCurrency("RUB");
      setRecipient("40817810000000001234");
      setAmount("15000.00");
    } else {
      setCurrency("USDT");
      setRecipient("0x71C7656EC7ab88b098defB751B7401B5f6d8976F");
      setAmount("100.00");
    }
  }

  function handleCurrencyChange(nextCurrency: CurrencyCode) {
    setCurrency(nextCurrency);
    if (rail === "CRYPTO") {
      if (nextCurrency === "BTC") {
        setRecipient("bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh");
        setAmount("0.0050");
      } else if (nextCurrency === "ETH") {
        setRecipient("0x71C7656EC7ab88b098defB751B7401B5f6d8976F");
        setAmount("0.10");
      } else {
        setRecipient("0x71C7656EC7ab88b098defB751B7401B5f6d8976F");
        setAmount("100.00");
      }
    }
  }

  async function submitOperation(stepUp?: { password?: string; totpCode?: string }) {
    setCreating(true);
    setErrorMsg(null);
    setStepUpError(null);
    try {
      const normalizedRecipient =
        rail === "BANK" ? recipient.trim().toUpperCase() : recipient.trim();
      await api.createOperation({
        transfer_rail: rail,
        recipient_account: normalizedRecipient,
        amount: amount.trim(),
        currency,
        description: description.trim(),
        step_up_password: stepUp?.password,
        step_up_totp_code: stepUp?.totpCode,
      });
      setStepUpOpen(false);
      setDescription("");
      await loadOperations();
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "STEP_UP_REQUIRED") {
        setStepUpOpen(true);
      } else if (stepUpOpen) {
        setStepUpError(err instanceof ApiClientError ? err.message : "Ошибка Step-Up проверки.");
      } else {
        setErrorMsg(err instanceof ApiClientError ? err.message : "Ошибка создания операции.");
      }
    } finally {
      setCreating(false);
    }
  }

  function handleCreateClick(e: React.FormEvent) {
    e.preventDefault();
    const numeric = Number.parseFloat(amount);
    const activeThreshold = resolveThreshold(rail, currency);
    if (!Number.isNaN(numeric) && numeric >= activeThreshold) {
      setStepUpError(null);
      setStepUpOpen(true);
      return;
    }
    void submitOperation();
  }

  async function handleReview(id: string, decision: "APPROVED" | "REJECTED") {
    setReviewingId(id);
    setErrorMsg(null);
    try {
      await api.reviewOperation(id, {
        decision,
        review_note: decision === "APPROVED" ? "Проверено сотрудником" : "Отклонено политикой риска",
      });
      await loadOperations();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Не удалось обработать заявку.");
    } finally {
      setReviewingId(null);
    }
  }

  const activeThreshold = resolveThreshold(rail, currency);

  return (
    <div className="space-y-6 tab-panel-enter" data-testid="operations-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#115E35] text-[#A3E635]">
            <Landmark className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-[#0E1713]">
              Демо-интеграция: Банковские и криптопереводы (SUT)
            </h2>
            <p className="text-sm text-[#526058]">
              Прикладной пример работы модуля Auth: RBAC, BOLA, Step-Up от порога и AML-контроль.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadOperations()}
          className="btn-touch inline-flex items-center gap-2 border border-black/12 bg-white px-4 text-sm font-medium text-[#0E1713] hover:bg-stone-100"
        >
          <span>Обновить список</span>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <section className="card-obsidian p-5 flex flex-wrap items-center justify-between gap-4">
        <FestiveOrnament
          variant="mittens"
          alt="Новогодние варежки и леденцы"
          className="hidden sm:block absolute right-6 -top-11 h-16 w-16 z-20"
        />
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A3E635]">
            <ShieldCheck className="h-4 w-4" />
            <span>Как показать это на защите за 1 минуту</span>
          </div>
          <p className="text-xs sm:text-sm text-white/85 max-w-2xl">
            <span className="font-bold text-white">Шаг 1 (Клиент):</span> создай перевод (до {activeThreshold} {currency} ждёт <code className="font-mono text-[#A3E635]">Operator</code>, от {activeThreshold} спросит пароль и уйдёт к <code className="font-mono text-[#A3E635]">Compliance</code>).{" "}
            <span className="font-bold text-white">Шаг 2:</span> переключи роль в шапке сверху → появятся кнопки одобрения.
          </p>
        </div>
        <div className="flex items-center gap-1.5 rounded-full bg-white/10 p-1">
          <button
            type="button"
            data-testid="rail-bank"
            onClick={() => handleRailSwitch("BANK")}
            className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
              rail === "BANK"
                ? "bg-[#A3E635] text-[#0E1713]"
                : "text-white/75 hover:text-white"
            }`}
          >
            <Landmark className="h-3.5 w-3.5" />
            <span>Банк (RUB/USD/EUR)</span>
          </button>
          <button
            type="button"
            data-testid="rail-crypto"
            onClick={() => handleRailSwitch("CRYPTO")}
            className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
              rail === "CRYPTO"
                ? "bg-[#A3E635] text-[#0E1713]"
                : "text-white/75 hover:text-white"
            }`}
          >
            <Bitcoin className="h-3.5 w-3.5" />
            <span>Крипто (USDT/BTC/ETH)</span>
          </button>
        </div>
      </section>

      {errorMsg && (
        <div
          role="alert"
          data-testid="ops-error"
          className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{errorMsg}</span>
        </div>
      )}

      {canCreate && (
        <section className="card-surface p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-bold text-[#0E1713]">
              {rail === "BANK" ? "Новый банковский перевод" : "Новый криптовалютный перевод"}
            </h3>
            <span className="rounded-full bg-[#F3F4EE] px-3 py-1 font-mono text-xs font-semibold text-[#115E35]">
              Step-Up от {activeThreshold} {currency}
            </span>
          </div>
          <form onSubmit={handleCreateClick} className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className="md:col-span-2">
              <label htmlFor="op-recipient" className="mb-1.5 block text-sm font-medium text-[#0E1713]">
                {rail === "BANK" ? "Счёт / IBAN получателя" : "Адрес криптокошелька (EVM / BTC / TRON)"}
              </label>
              <input
                id="op-recipient"
                data-testid="op-recipient"
                type="text"
                value={recipient}
                onChange={(e) => setRecipient(e.target.value)}
                required
                className="input-control w-full font-mono text-xs sm:text-sm"
              />
            </div>
            <div>
              <label htmlFor="op-amount" className="mb-1.5 block text-sm font-medium text-[#0E1713]">
                Сумма
              </label>
              <input
                id="op-amount"
                data-testid="op-amount"
                type="number"
                step={rail === "CRYPTO" ? "0.0001" : "0.01"}
                min={rail === "CRYPTO" ? "0.0001" : "0.01"}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                required
                className="input-control w-full font-mono"
              />
            </div>
            <div>
              <label htmlFor="op-currency" className="mb-1.5 block text-sm font-medium text-[#0E1713]">
                {rail === "BANK" ? "Валюта" : "Актив"}
              </label>
              <select
                id="op-currency"
                data-testid="op-currency"
                value={currency}
                onChange={(e) => handleCurrencyChange(e.target.value as CurrencyCode)}
                className="input-control w-full font-mono"
              >
                {rail === "BANK" ? (
                  <>
                    <option value="RUB">RUB</option>
                    <option value="USD">USD</option>
                    <option value="EUR">EUR</option>
                  </>
                ) : (
                  <>
                    <option value="USDT">USDT</option>
                    <option value="BTC">BTC</option>
                    <option value="ETH">ETH</option>
                  </>
                )}
              </select>
            </div>
            <div className="md:col-span-4">
              <label htmlFor="op-desc" className="mb-1.5 block text-sm font-medium text-[#0E1713]">
                Назначение / Memo (необязательно)
              </label>
              <input
                id="op-desc"
                data-testid="op-description"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder={
                  rail === "BANK" ? "Оплата по договору" : "Вывод на холодный кошелёк"
                }
                className="input-control w-full"
              />
            </div>
            <div className="md:col-span-4 pt-1">
              <button
                type="submit"
                disabled={creating}
                data-testid="op-submit"
                className="btn-touch btn-lime inline-flex items-center gap-2 px-6 text-sm disabled:opacity-50"
              >
                <span>
                  {creating
                    ? "Отправка..."
                    : rail === "BANK"
                      ? "Создать банковский перевод"
                      : "Создать криптоперевод"}
                </span>
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="space-y-3 md:hidden" data-testid="operations-cards-mobile">
        {loading ? (
          <div className="card-surface p-6 text-center text-sm text-[#526058]">
            Загрузка операций...
          </div>
        ) : operations.length === 0 ? (
          <div className="card-surface p-6 text-center text-sm text-[#526058]">
            Операций пока нет.
          </div>
        ) : (
          operations.map((op) => {
            const showReview =
              (op.status === "PENDING" && canReviewStd) ||
              (op.status === "REVIEW" && canReviewAml);
            return (
              <div key={op.id} className="card-surface p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge value={op.transfer_rail} />
                    <span className="font-mono text-base font-bold text-[#0E1713]">
                      {op.amount} {op.currency}
                    </span>
                  </div>
                  <StatusBadge value={op.status} />
                </div>
                <div className="text-xs text-[#526058] space-y-1">
                  <p className="font-mono break-all text-[#0E1713]">Реквизит: {op.recipient_account}</p>
                  <p>Контроль: {op.requires_step_up ? "Step-Up подтверждён" : "Стандарт"}</p>
                  {op.review_note && <p>Комментарий: {op.review_note}</p>}
                </div>
                {showReview ? (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      type="button"
                      disabled={reviewingId === op.id}
                      onClick={() => void handleReview(op.id, "APPROVED")}
                      className="btn-touch inline-flex items-center gap-1.5 border border-emerald-200 bg-emerald-50 px-3 text-xs font-semibold text-emerald-800"
                    >
                      <span>Одобрить заявку</span>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={reviewingId === op.id}
                      onClick={() => void handleReview(op.id, "REJECTED")}
                      className="btn-touch inline-flex items-center gap-1.5 border border-rose-200 bg-rose-50 px-3 text-xs font-semibold text-rose-800"
                    >
                      <span>Отклонить заявку</span>
                      <XCircle className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <p className="text-xs font-medium text-[#115E35]">
                    {op.status === "PENDING"
                      ? "Ожидает одобрения от роли Operator (выберите её сверху)"
                      : op.status === "REVIEW"
                        ? "Ожидает AML-проверки от роли Compliance (выберите её сверху)"
                        : op.review_note || "Завершено"}
                  </p>
                )}
              </div>
            );
          })
        )}
      </section>

      <section className="card-surface hidden md:block">
        <div className="overflow-x-auto overflow-hidden rounded-[18px]">
          <table className="w-full text-left text-sm" data-testid="operations-table">
            <thead className="border-b border-black/8 bg-[#F3F4EE] text-xs uppercase tracking-wider text-[#526058]">
              <tr>
                <th className="px-4 py-3">Канал</th>
                <th className="px-4 py-3">Счёт / Кошелёк</th>
                <th className="px-4 py-3">Сумма</th>
                <th className="px-4 py-3">Статус</th>
                <th className="px-4 py-3">Step-Up</th>
                <th className="px-4 py-3">Действия</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/6">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#526058]">
                    Загрузка операций...
                  </td>
                </tr>
              ) : operations.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#526058]">
                    Операций пока нет.
                  </td>
                </tr>
              ) : (
                operations.map((op) => {
                  const showReview =
                    (op.status === "PENDING" && canReviewStd) ||
                    (op.status === "REVIEW" && canReviewAml);
                  return (
                    <tr key={op.id} className="hover:bg-[#F3F4EE]/60 transition-colors">
                      <td className="px-4 py-3">
                        <StatusBadge value={op.transfer_rail} />
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-[#0E1713] break-all max-w-[230px]">
                        {op.recipient_account}
                      </td>
                      <td className="px-4 py-3 font-mono font-bold text-[#0E1713] whitespace-nowrap">
                        {op.amount} {op.currency}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge value={op.status} />
                      </td>
                      <td className="px-4 py-3 text-xs text-[#526058]">
                        {op.requires_step_up ? "Подтверждён" : "Стандарт"}
                      </td>
                      <td className="px-4 py-3">
                        {showReview ? (
                          <div className="flex flex-wrap gap-2">
                            <button
                              type="button"
                              disabled={reviewingId === op.id}
                              onClick={() => void handleReview(op.id, "APPROVED")}
                              data-testid={`approve-op-${op.id}`}
                              className="btn-touch inline-flex items-center gap-1.5 border border-emerald-200 bg-emerald-50 px-3 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                            >
                              <span>Одобрить заявку</span>
                              <CheckCircle2 className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              disabled={reviewingId === op.id}
                              onClick={() => void handleReview(op.id, "REJECTED")}
                              data-testid={`reject-op-${op.id}`}
                              className="btn-touch inline-flex items-center gap-1.5 border border-rose-200 bg-rose-50 px-3 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                            >
                              <span>Отклонить заявку</span>
                              <XCircle className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ) : (
                          <span className="text-xs font-medium text-[#526058]">
                            {op.status === "PENDING"
                              ? "Ждёт роль Operator"
                              : op.status === "REVIEW"
                                ? "Ждёт роль Compliance"
                                : op.review_note || "—"}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      <StepUpModal
        open={stepUpOpen}
        title="Подтверждение критичного перевода"
        description={`Операция (${rail}) на сумму ${amount} ${currency} превышает порог контроля (${activeThreshold} ${currency}). Подтвердите действие.`}
        totpEnabled={user.totp_enabled}
        busy={creating}
        errorMessage={stepUpError}
        onCancel={() => setStepUpOpen(false)}
        onConfirm={(creds) => void submitOperation(creds)}
      />
    </div>
  );
}
