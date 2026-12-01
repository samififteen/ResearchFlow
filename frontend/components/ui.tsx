import type { ReactNode } from "react";

import { cn, STATUS_LABELS, statusTone } from "@/lib/utils";

const TONES = {
  neutral: "border-line text-ink-soft",
  accent: "border-accent/60 text-accent",
  positive: "border-positive/60 text-positive",
  warning: "border-caution/60 text-caution",
  danger: "border-danger/60 text-danger",
} as const;

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: keyof typeof TONES;
  className?: string;
  dot?: boolean;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 border px-1.5 py-[2px] font-mono text-[10px] uppercase tracking-[0.1em]",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusPill({ status, className }: { status: string; className?: string }) {
  return (
    <Badge tone={statusTone(status)} className={className}>
      {STATUS_LABELS[status] ?? status}
    </Badge>
  );
}

export function Progress({
  value,
  className,
  tone = "accent",
  showTicks = true,
}: {
  value: number;
  className?: string;
  tone?: "accent" | "positive" | "warning" | "danger";
  showTicks?: boolean;
}) {
  const palette = {
    accent: "bg-accent",
    positive: "bg-positive",
    warning: "bg-caution",
    danger: "bg-danger",
  };
  const clamped = Math.min(100, Math.max(0, value));
  return (
    <div className={cn("relative", className)}>
      <div className="h-px w-full bg-line" />
      <div
        className={cn("absolute left-0 top-0 h-px transition-[width] duration-500", palette[tone])}
        style={{ width: `${clamped}%` }}
      />
      {showTicks && (
        <div className="mt-1 flex justify-between">
          {[0, 25, 50, 75, 100].map((tick) => (
            <span key={tick} className="h-1 w-px bg-line" />
          ))}
        </div>
      )}
    </div>
  );
}

export function Kpi({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="border-t border-ink pt-3">
      <div className="flex items-start justify-between gap-3">
        <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">{label}</p>
        {icon && <span className="text-muted">{icon}</span>}
      </div>
      <p className="kpi-value mt-2.5">{value}</p>
      {hint && <p className="mt-1 text-xs leading-relaxed text-muted">{hint}</p>}
    </div>
  );
}

export function SectionLabel({ children }: { children: ReactNode }) {
  return (
    <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted">{children}</p>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center border border-dashed border-line-strong px-6 py-14 text-center">
      {icon && <div className="mb-3 text-muted">{icon}</div>}
      <p className="font-serif text-lg text-ink">{title}</p>
      {description && (
        <p className="mt-2 max-w-md text-sm leading-relaxed text-muted">{description}</p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-block h-3.5 w-3.5 animate-spin rounded-full border border-ink/25 border-t-ink",
        className,
      )}
      role="status"
      aria-label="Loading"
    />
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("shimmer animate-pulse bg-paper-deep", className)} />;
}

export function DemoBadge({ className }: { className?: string }) {
  return (
    <Badge tone="warning" className={className}>
      Sample data
    </Badge>
  );
}

export function InlineError({ message }: { message: string }) {
  return (
    <div className="border-l-2 border-danger py-2 pl-3 text-sm text-danger">{message}</div>
  );
}

export function Divider({ className }: { className?: string }) {
  return <div className={cn("hairline my-6", className)} />;
}

export function Field({
  label,
  hint,
  children,
  className,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block", className)}>
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-xs text-muted">{hint}</span>}
    </label>
  );
}
