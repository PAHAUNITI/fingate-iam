import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Lock,
  ShieldAlert,
  XCircle,
} from "lucide-react";

type BadgeTone = "success" | "warning" | "danger" | "neutral" | "accent" | "lime";

const TONE_MAP: Record<BadgeTone, string> = {
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  lime: "bg-[#A3E635]/28 text-[#143D16] border-[#65A30D]/35",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  danger: "bg-rose-50 text-rose-800 border-rose-200",
  accent: "bg-[#115E35]/10 text-[#115E35] border-[#115E35]/25",
  neutral: "bg-stone-100 text-stone-700 border-stone-200",
};

function resolveMeta(value: string): { tone: BadgeTone; label: string; Icon: typeof CheckCircle2 } {
  switch (value) {
    case "ACTIVE":
      return { tone: "lime", label: "Активен", Icon: CheckCircle2 };
    case "LOCKED":
      return { tone: "warning", label: "Заблокирован", Icon: Lock };
    case "DISABLED":
      return { tone: "danger", label: "Отключён", Icon: XCircle };
    case "PENDING":
      return { tone: "neutral", label: "Ожидает проверки", Icon: Clock };
    case "REVIEW":
      return { tone: "warning", label: "AML-проверка", Icon: AlertTriangle };
    case "APPROVED":
      return { tone: "success", label: "Одобрена", Icon: CheckCircle2 };
    case "REJECTED":
      return { tone: "danger", label: "Отклонена", Icon: XCircle };
    case "SUCCESS":
      return { tone: "success", label: "Успех", Icon: CheckCircle2 };
    case "FAILURE":
      return { tone: "warning", label: "Отказ", Icon: AlertTriangle };
    case "BLOCKED":
      return { tone: "danger", label: "Блокировка", Icon: Lock };
    case "ALERT":
      return { tone: "danger", label: "Инцидент ИБ", Icon: ShieldAlert };
    case "BANK":
      return { tone: "accent", label: "Банк", Icon: CheckCircle2 };
    case "CRYPTO":
      return { tone: "lime", label: "Крипто", Icon: CheckCircle2 };
    default:
      return { tone: "accent", label: value, Icon: CheckCircle2 };
  }
}

export function StatusBadge({ value }: { value: string }) {
  const { tone, label, Icon } = resolveMeta(value);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider border ${TONE_MAP[tone]}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
