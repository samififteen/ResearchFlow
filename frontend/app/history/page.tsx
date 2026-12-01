"use client";

import {
  ArrowUpRight,
  Columns2,
  History as HistoryIcon,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/interactive";
import { useRequireAuth } from "@/components/providers/auth-provider";
import { Badge, EmptyState, InlineError, Progress, Skeleton, StatusPill } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Report, SessionListItem, SessionSnapshot } from "@/lib/types";
import { cn, DEPTH_LABELS, formatDate, relativeTime, truncate } from "@/lib/utils";

const STATUS_FILTERS = [
  { key: "all", label: "All" },
  { key: "completed", label: "Completed" },
  { key: "running", label: "In progress" },
  { key: "failed", label: "Failed" },
  { key: "cancelled", label: "Cancelled" },
];

export default function HistoryPage() {
  const { user } = useRequireAuth();
  const router = useRouter();

  const [items, setItems] = useState<SessionListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [status, setStatus] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selected, setSelected] = useState<string[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<SessionListItem | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareData, setCompareData] = useState<
    { snapshot: SessionSnapshot; report: Report | null }[] | null
  >(null);
  const [resuming, setResuming] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(query.trim()), 320);
    return () => clearTimeout(timer);
  }, [query]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.research.list({
        q: debounced || undefined,
        status: status === "all" ? undefined : status,
        page,
        page_size: 9,
      });
      setItems(response.items);
      setTotal(response.total);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [debounced, status, page]);

  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  useEffect(() => {
    setPage(1);
    setSelected([]);
  }, [debounced, status]);

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.research.remove(deleteTarget.id);
      setDeleteTarget(null);
      setSelected((current) => current.filter((id) => id !== deleteTarget.id));
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setDeleting(false);
    }
  }

  async function resume(session: SessionListItem) {
    setResuming(session.id);
    setError(null);
    try {
      await api.research.resume(session.id);
      router.push(`/research/${session.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setResuming(null);
    }
  }

  async function openCompare() {
    if (selected.length !== 2) return;
    setCompareOpen(true);
    setCompareData(null);
    try {
      const results = await Promise.all(
        selected.map(async (id) => {
          const snapshot = await api.research.get(id);
          let report: Report | null = null;
          if (snapshot.session.report_id) {
            report = await api.reports.get(id).catch(() => null);
          }
          return { snapshot, report };
        }),
      );
      setCompareData(results);
    } catch (err) {
      setError(errorMessage(err));
      setCompareOpen(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / 9));
  const selectedItems = useMemo(
    () => items.filter((item) => selected.includes(item.id)),
    [items, selected],
  );

  return (
    <AppShell
      title="Research history"
      subtitle={`${total} session${total === 1 ? "" : "s"} in this workspace`}
      actions={
        <Link href="/research/new" className="btn-primary">
          <Plus className="h-4 w-4" /> New research
        </Link>
      }
    >
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search research topics…"
            className="input pl-9"
          />
        </div>
        <div className="flex flex-wrap gap-1">
          {STATUS_FILTERS.map((filter) => (
            <button
              key={filter.key}
              onClick={() => setStatus(filter.key)}
              className={cn(
                "rounded-none border px-3 py-2 text-xs transition",
                status === filter.key
                  ? "border-accent/40 bg-accent/10 text-ink"
                  : "border-line text-muted hover:text-ink",
              )}
            >
              {filter.label}
            </button>
          ))}
        </div>
        <button
          onClick={openCompare}
          disabled={selected.length !== 2}
          className="btn-secondary"
          title="Select exactly two sessions to compare"
        >
          <Columns2 className="h-4 w-4" /> Compare {selected.length > 0 && `(${selected.length})`}
        </button>
      </div>

      {error && (
        <div className="mb-4">
          <InlineError message={error} />
        </div>
      )}

      {selected.length > 0 && (
        <div className="mb-3 flex items-center gap-3 rounded-none border border-accent/25 bg-accent/[0.05] px-4 py-2.5 text-xs text-ink-soft">
          <span>
            {selected.length} selected · choose two to compare
          </span>
          <button onClick={() => setSelected([])} className="ml-auto inline-flex items-center gap-1 text-muted hover:text-ink">
            <X className="h-3.5 w-3.5" /> Clear
          </button>
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-[104px]" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="panel p-6">
          <EmptyState
            icon={<HistoryIcon className="h-5 w-5" />}
            title={debounced || status !== "all" ? "No sessions match your filters" : "No research sessions yet"}
            description={
              debounced || status !== "all"
                ? "Try a different search term or status filter."
                : "Your completed and in-progress research sessions will be listed here."
            }
            action={
              <Link href="/research/new" className="btn-primary">
                <Plus className="h-4 w-4" /> Start research
              </Link>
            }
          />
        </div>
      ) : (
        <ul className="space-y-2.5">
          {items.map((session) => {
            const isSelected = selected.includes(session.id);
            const running = !["completed", "failed", "cancelled"].includes(session.status);
            return (
              <li
                key={session.id}
                className={cn(
                  "panel p-4 transition sm:p-5",
                  isSelected && "border-accent/40 bg-accent/[0.04]",
                )}
              >
                <div className="flex flex-wrap items-start gap-4">
                  <button
                    onClick={() =>
                      setSelected((current) =>
                        current.includes(session.id)
                          ? current.filter((id) => id !== session.id)
                          : current.length >= 2
                            ? [current[1], session.id]
                            : [...current, session.id],
                      )
                    }
                    aria-label="Select session for comparison"
                    className={cn(
                      "mt-1 grid h-4 w-4 shrink-0 place-items-center rounded border transition",
                      isSelected ? "border-accent bg-accent text-paper" : "border-line-strong hover:border-accent/60",
                    )}
                  >
                    {isSelected && <span className="text-[10px] leading-none">✓</span>}
                  </button>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusPill status={session.status} />
                      <Badge>{DEPTH_LABELS[session.depth] ?? session.depth}</Badge>
                      {session.domain && <span className="text-2xs text-muted">{session.domain}</span>}
                      {session.demo_mode && <Badge tone="warning">Demo</Badge>}
                      {typeof session.quality_score === "number" && (
                        <Badge tone={session.quality_score >= 70 ? "positive" : "warning"}>
                          QA {session.quality_score}
                        </Badge>
                      )}
                    </div>
                    <Link
                      href={`/research/${session.id}${session.status === "completed" ? "?tab=report" : ""}`}
                      className="mt-2 block text-sm font-medium leading-relaxed text-ink hover:text-ink"
                    >
                      {session.question}
                    </Link>
                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-2xs text-muted">
                      <span>{formatDate(session.created_at)}</span>
                      <span>{relativeTime(session.created_at)}</span>
                      <span>{session.sources_count} sources</span>
                      <span>{session.claims_count} claims</span>
                      {session.report_title && <span className="truncate">· {truncate(session.report_title, 60)}</span>}
                    </div>
                    {running && (
                      <div className="mt-3 max-w-sm">
                        <Progress value={session.progress} />
                      </div>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    {["failed", "cancelled"].includes(session.status) && (
                      <button
                        onClick={() => resume(session)}
                        disabled={resuming === session.id}
                        className="btn-secondary h-9 px-2.5 text-xs"
                      >
                        <RotateCcw className="h-3.5 w-3.5" /> Resume
                      </button>
                    )}
                    <Link
                      href={`/research/${session.id}${session.status === "completed" ? "?tab=report" : ""}`}
                      className="btn-secondary h-9 px-2.5 text-xs"
                    >
                      Open <ArrowUpRight className="h-3.5 w-3.5" />
                    </Link>
                    <button
                      onClick={() => setDeleteTarget(session)}
                      className="btn-ghost h-9 px-2.5 text-danger hover:bg-danger/10"
                      aria-label="Delete session"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {totalPages > 1 && (
        <div className="mt-5 flex items-center justify-between text-xs text-muted">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <button onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page === 1} className="btn-secondary h-8">
              Previous
            </button>
            <button
              onClick={() => setPage((value) => Math.min(totalPages, value + 1))}
              disabled={page === totalPages}
              className="btn-secondary h-8"
            >
              Next
            </button>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete research session?"
        footer={
          <>
            <button onClick={() => setDeleteTarget(null)} className="btn-ghost">Cancel</button>
            <button onClick={confirmDelete} disabled={deleting} className="btn-danger">
              {deleting ? "Deleting…" : "Delete permanently"}
            </button>
          </>
        }
      >
        <p className="text-sm text-ink-soft">
          This removes the session, all retrieved sources, claims, agent logs and every report
          version. Shared links will stop working.
        </p>
        {deleteTarget && (
          <p className="mt-3 rounded-none border border-line bg-paper-card px-3 py-2 text-xs text-muted">
            {deleteTarget.question}
          </p>
        )}
      </Modal>

      <Modal open={compareOpen} onClose={() => setCompareOpen(false)} title="Compare research sessions" width="max-w-4xl">
        {!compareData ? (
          <div className="py-8 text-center text-sm text-muted">Loading both sessions…</div>
        ) : (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              {compareData.map(({ snapshot, report }) => {
                const claims = snapshot.claims;
                const verdictCount = (statusKey: string) =>
                  claims.filter((claim) => claim.status === statusKey).length;
                const rows = [
                  ["Status", snapshot.session.status],
                  ["Depth", DEPTH_LABELS[snapshot.session.depth] ?? snapshot.session.depth],
                  ["Sources", String(snapshot.session.sources_count)],
                  ["Claims", String(claims.length)],
                  ["Verified", String(verdictCount("verified"))],
                  ["Unsupported", String(verdictCount("unsupported"))],
                  ["Contradictions", String(snapshot.session.analysis?.contradictions?.length ?? 0)],
                  ["QA score", snapshot.session.quality ? `${snapshot.session.quality.score}/100` : "—"],
                  ["Report words", report ? String(report.word_count) : "—"],
                ];
                return (
                  <div key={snapshot.session.id} className="rounded-none border border-line bg-paper-card p-4">
                    <p className="text-xs font-medium leading-relaxed text-ink">
                      {snapshot.session.question}
                    </p>
                    <p className="mt-1 text-2xs text-muted">
                      {snapshot.session.domain} · {formatDate(snapshot.session.created_at)}
                    </p>
                    <dl className="mt-3 space-y-1.5">
                      {rows.map(([label, value]) => (
                        <div key={label} className="flex items-center justify-between text-xs">
                          <dt className="text-muted">{label}</dt>
                          <dd className="font-mono text-ink-soft">{value}</dd>
                        </div>
                      ))}
                    </dl>
                    {report?.executive_summary && (
                      <p className="mt-3 border-t border-line pt-3 text-2xs leading-relaxed text-muted">
                        {truncate(report.executive_summary, 320)}
                      </p>
                    )}
                    <Link
                      href={`/research/${snapshot.session.id}?tab=report`}
                      className="mt-3 inline-flex items-center gap-1 text-2xs text-accent-soft hover:underline"
                    >
                      Open session <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  </div>
                );
              })}
            </div>
            <p className="text-2xs text-muted">
              Comparing {selectedItems.length} sessions. Metrics are read directly from each session&apos;s
              stored evidence.
            </p>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
