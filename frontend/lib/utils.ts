import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function relativeTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value).getTime();
  if (Number.isNaN(date)) return "—";
  const diff = Date.now() - date;
  const minutes = Math.round(diff / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(value);
}

export function durationLabel(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.round(seconds / 60);
  return `${minutes} min`;
}

export function clockDuration(start?: string | null, end?: string | null): string {
  if (!start) return "—";
  const startMs = new Date(start).getTime();
  const endMs = end ? new Date(end).getTime() : Date.now();
  const total = Math.max(0, Math.round((endMs - startMs) / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  if (minutes === 0) return `${seconds}s`;
  return `${minutes}m ${seconds.toString().padStart(2, "0")}s`;
}

export const STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  planning: "Planning",
  researching: "Researching",
  verifying: "Verifying",
  analyzing: "Analysing",
  writing: "Writing",
  reviewing: "Reviewing",
  revising: "Revising",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
  running: "Running",
  requires_review: "Requires review",
  partially_supported: "Partially supported",
  unsupported: "Unsupported",
  contradictory: "Contradictory",
  unverified: "Unverified",
  verified: "Verified",
};

export function statusTone(status: string): "neutral" | "accent" | "positive" | "warning" | "danger" {
  switch (status) {
    case "completed":
    case "verified":
      return "positive";
    case "running":
    case "planning":
    case "researching":
    case "verifying":
    case "analyzing":
    case "writing":
    case "reviewing":
    case "revising":
    case "pending":
      return "accent";
    case "partially_supported":
    case "requires_review":
      return "warning";
    case "unsupported":
    case "contradictory":
    case "failed":
    case "cancelled":
      return "danger";
    default:
      return "neutral";
  }
}

export const DEPTH_LABELS: Record<string, string> = {
  quick: "Quick",
  standard: "Standard",
  deep: "Deep",
};

export function truncate(value: string, limit: number): string {
  if (value.length <= limit) return value;
  return `${value.slice(0, limit).trimEnd()}…`;
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function percent(value: number, total: number): number {
  if (!total) return 0;
  return Math.round((value / total) * 100);
}
