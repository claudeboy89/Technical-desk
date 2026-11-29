import type { ReactNode } from "react";

export function Card({
  title,
  action,
  children,
  className = "",
}: {
  title?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-lg border border-surface-border bg-surface-raised p-5 ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex items-center justify-between">
          {title && <h2 className="text-base font-semibold text-gray-100">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

const BADGE_COLORS: Record<string, string> = {
  // operators / agents
  active: "bg-emerald-500/15 text-emerald-400",
  running: "bg-emerald-500/15 text-emerald-400",
  paused: "bg-amber-500/15 text-amber-400",
  disabled: "bg-gray-500/15 text-gray-400",
  stopped: "bg-gray-500/15 text-gray-400",
  error: "bg-red-500/15 text-red-400",
  // execution / leg statuses
  selected: "bg-gray-500/15 text-gray-300",
  validating: "bg-sky-500/15 text-sky-400",
  prepared: "bg-sky-500/15 text-sky-400",
  authorized: "bg-indigo-500/15 text-indigo-400",
  submitting: "bg-amber-500/15 text-amber-400",
  pending: "bg-amber-500/15 text-amber-400",
  unknown: "bg-amber-600/15 text-amber-500",
  submitted: "bg-sky-500/15 text-sky-400",
  completed: "bg-emerald-500/15 text-emerald-400",
  accepted: "bg-emerald-500/15 text-emerald-400",
  settled: "bg-emerald-600/15 text-emerald-500",
  partial: "bg-orange-500/15 text-orange-400",
  failed: "bg-red-500/15 text-red-400",
  rejected: "bg-red-500/15 text-red-400",
  voided: "bg-gray-500/15 text-gray-400",
  cancelled: "bg-gray-500/15 text-gray-400",
  closed_with_exposure: "bg-red-600/15 text-red-500",
  // surebet status
  detected: "bg-emerald-500/15 text-emerald-400",
  stale: "bg-amber-500/15 text-amber-400",
  invalidated: "bg-red-500/15 text-red-400",
  expired: "bg-gray-500/15 text-gray-400",
};

export function Badge({ value }: { value: string }) {
  const classes = BADGE_COLORS[value] ?? "bg-gray-500/15 text-gray-300";
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium uppercase tracking-wide ${classes}`}>
      {value.replace(/_/g, " ")}
    </span>
  );
}

export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger";
}) {
  const variants = {
    primary: "bg-emerald-600 text-white hover:bg-emerald-500 disabled:bg-emerald-900",
    secondary:
      "bg-surface-border text-gray-100 hover:bg-surface-border/70 disabled:text-gray-500",
    danger: "bg-red-600 text-white hover:bg-red-500 disabled:bg-red-900",
  };
  return (
    <button
      className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-400">
      {message}
    </div>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="py-6 text-center text-sm text-gray-500">{children}</p>;
}

export function Spinner() {
  return (
    <div
      className="h-4 w-4 animate-spin rounded-full border-2 border-gray-600 border-t-emerald-400"
      aria-label="cargando"
    />
  );
}
