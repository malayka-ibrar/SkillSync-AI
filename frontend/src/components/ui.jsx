import { Loader2, AlertCircle, Inbox, Star } from "lucide-react";

export const cx = (...a) => a.filter(Boolean).join(" ");

export function Button({ variant = "primary", className, loading, children, ...p }) {
  const styles = {
    primary: "bg-brand-600 text-white hover:bg-brand-700",
    navy: "bg-navy-900 text-white hover:bg-navy-800",
    outline: "border border-slate-300 bg-white text-navy-900 hover:bg-slate-50",
    ghost: "text-navy-800 hover:bg-brand-50",
    danger: "border border-red-200 bg-white text-red-700 hover:bg-red-50",
  }[variant];
  return (
    <button {...p} disabled={p.disabled || loading}
      className={cx("inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60", styles, className)}>
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}{children}
    </button>
  );
}

export const Card = ({ className, children }) => (
  <div className={cx("rounded-xl border border-slate-200 bg-white p-5 shadow-sm", className)}>{children}</div>
);

export const Badge = ({ tone = "slate", children }) => {
  const t = { slate: "bg-slate-100 text-slate-700", blue: "bg-brand-100 text-brand-700", green: "bg-emerald-100 text-emerald-800",
    amber: "bg-amber-100 text-amber-800", red: "bg-red-100 text-red-700", navy: "bg-navy-900 text-white" }[tone];
  return <span className={cx("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold", t)}>{children}</span>;
};

export const Spinner = ({ label = "Loading…" }) => (
  <div className="flex items-center justify-center gap-2 py-16 text-slate-500"><Loader2 className="h-5 w-5 animate-spin" /> {label}</div>
);

export const ErrorBox = ({ message, onRetry }) => message ? (
  <div role="alert" className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
    <div className="flex-1">{message}</div>
    {onRetry && <button onClick={onRetry} className="font-semibold underline">Try again</button>}
  </div>
) : null;

export const Notice = ({ tone = "blue", children }) => children ? (
  <div className={cx("rounded-lg border p-3 text-sm", tone === "green" ? "border-emerald-200 bg-emerald-50 text-emerald-900" : tone === "amber" ? "border-amber-200 bg-amber-50 text-amber-900" : "border-brand-100 bg-brand-50 text-navy-900")}>{children}</div>
) : null;

export const EmptyState = ({ title, text, action }) => (
  <div className="flex flex-col items-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
    <Inbox className="mb-3 h-8 w-8 text-slate-400" />
    <h3 className="font-bold text-navy-900">{title}</h3>
    {text && <p className="mt-1 max-w-md text-sm text-slate-600">{text}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const PageHeader = ({ title, subtitle, actions }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
    <div><h1 className="text-2xl font-extrabold text-navy-900">{title}</h1>{subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}</div>
    <div className="flex flex-wrap gap-2">{actions}</div>
  </div>
);

export const Field = ({ label, hint, children }) => (
  <label className="block text-sm">
    <span className="mb-1 block font-semibold text-navy-900">{label}</span>{children}
    {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
  </label>
);
export const inputCls = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-brand-600";

export const Skills = ({ items = [], tone = "blue", max = 8 }) => (
  <div className="flex flex-wrap gap-1.5">
    {items.slice(0, max).map((s) => <Badge key={s} tone={tone}>{s}</Badge>)}
    {items.length > max && <Badge>+{items.length - max}</Badge>}
  </div>
);

export function ScoreRing({ percent, size = 56 }) {
  const r = (size - 8) / 2, c = 2 * Math.PI * r, off = c * (1 - percent / 100);
  const color = percent >= 70 ? "#059669" : percent >= 45 ? "#2563eb" : "#d97706";
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} aria-label={`${percent}% match`}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2e8f0" strokeWidth="6" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="6" strokeDasharray={c} strokeDashoffset={off} strokeLinecap="round" />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-sm font-extrabold text-navy-900">{percent}%</span>
    </div>
  );
}

export const StarInput = ({ value, onChange }) => (
  <div className="flex gap-1" role="radiogroup">
    {[1, 2, 3, 4, 5].map((n) => (
      <button key={n} type="button" onClick={() => onChange(n)} aria-label={`${n} star${n > 1 ? "s" : ""}`} aria-checked={value === n} role="radio">
        <Star className={cx("h-7 w-7", n <= value ? "fill-amber-400 text-amber-400" : "text-slate-300")} />
      </button>
    ))}
  </div>
);

export const money = (j) => {
  if (j.budget_min == null && j.budget_max == null) return "Not listed";
  const f = (n) => (n >= 1000 ? `${Math.round(n / 1000)}k` : n);
  const per = { hourly: "/hr", monthly: "/mo", yearly: "/yr" }[j.budget_period] || "";
  const cur = j.currency === "USD" ? "$" : j.currency === "EUR" ? "€" : j.currency + " ";
  return j.budget_min != null && j.budget_max != null && j.budget_min !== j.budget_max
    ? `${cur}${f(j.budget_min)}–${f(j.budget_max)}${per}` : `${cur}${f(j.budget_max ?? j.budget_min)}${per}`;
};

export const timeAgo = (iso) => {
  if (!iso) return "unknown";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 86400 * 60) return `${Math.round(s / 86400)} d ago`;
  return new Date(iso).toLocaleDateString();
};

export const STATUS_LABEL = { saved: "Saved", proposal_draft: "Proposal Draft", applied: "Applied", pending: "Pending", shortlisted: "Shortlisted", rejected: "Rejected", completed: "Completed" };
export const STATUS_TONE = { saved: "slate", proposal_draft: "amber", applied: "blue", pending: "blue", shortlisted: "green", rejected: "red", completed: "navy" };
