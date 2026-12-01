"use client";

import {
  ArrowUpRight,
  BookOpenCheck,
  FileText,
  Layers,
  Plus,
  Search,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { AppShell, useProviders } from "@/components/app-shell";
import { ActivityChart, VerdictChart } from "@/components/charts";
import { useRequireAuth } from "@/components/providers/auth-provider";
import { Badge, EmptyState, InlineError, Kpi, Progress, Skeleton, StatusPill } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { DashboardStats } from "@/lib/types";
import { DEPTH_LABELS, relativeTime } from "@/lib/utils";

export default function DashboardPage() {
  const { user, loading: authLoading } = useRequireAuth();
  const providers = useProviders();
  const router = useRouter();

  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");

  const load = useCallback(async () => {
    setError(null);
    try {
      setStats(await api.dashboard.stats());
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  const firstName = (user?.full_name || "").split(" ")[0];

  return (
    <AppShell
      title={firstName ? `Welcome back, ${firstName}` : "Dashboard"}
      subtitle="Research activity across your workspace"
      actions={
        <Link href="/research/new" className="btn-primary">
          <Plus className="h-4 w-4" /> New research
        </Link>
      }
    >
      {error && (
        <div className="mb-4">
          <InlineError message={error} />
        </div>
      )}

      {providers?.demo_mode && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-none border border-caution/25 bg-caution/[0.06] px-4 py-3">
          <p className="text-xs leading-relaxed text-caution">
            <strong className="font-semibold">Demo mode.</strong>{" "}
            <span className="text-ink-soft">
              No LLM or search credentials are configured, so sessions use labelled sample providers.
              Every source is marked <span className="font-mono text-2xs">[DEMO]</span>.
            </span>
          </p>
          <Link href="/settings" className="text-2xs text-caution underline underline-offset-4">
            Provider setup
          </Link>
        </div>
      )}

      <div className="grid grid-cols-2 gap-x-8 gap-y-6 border-b border-ink pb-7 lg:grid-cols-4">
        {authLoading || !stats
          ? Array.from({ length: 4 }).map((_, index) => <Skeleton key={index} className="h-[118px]" />)
          : [
              {
                label: "Research sessions",
                value: stats.totals.sessions,
                hint: `${stats.totals.in_progress} in progress`,
                icon: <Layers className="h-4 w-4" />,
              },
              {
                label: "Completed reports",
                value: stats.totals.reports,
                hint: `${stats.totals.completed} sessions finished`,
                icon: <FileText className="h-4 w-4" />,
              },
              {
                label: "Sources collected",
                value: stats.totals.sources,
                hint: `${stats.totals.claims} claims extracted`,
                icon: <Search className="h-4 w-4" />,
              },
              {
                label: "Verified claims",
                value: stats.totals.verified_claims,
                hint: `avg. ${stats.totals.average_minutes} min per session`,
                icon: <BookOpenCheck className="h-4 w-4" />,
              },
            ].map((kpi) => (
              <Kpi key={kpi.label} label={kpi.label} value={kpi.value} hint={kpi.hint} icon={kpi.icon} />
            ))}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <section className="panel p-5">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Session activity</h2>
              <p className="mt-0.5 text-xs text-muted">Last 14 days</p>
            </div>
            <Badge tone="accent">
              <TrendingUp className="h-3 w-3" />
              {stats?.activity.reduce((sum, item) => sum + item.sessions, 0) ?? 0} runs
            </Badge>
          </div>
          <div className="mt-4">
            {stats ? <ActivityChart data={stats.activity} /> : <Skeleton className="h-[200px]" />}
          </div>
        </section>

        <section className="panel p-5">
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Claim verdicts</h2>
          <p className="mt-0.5 text-xs text-muted">Across all completed sessions</p>
          <div className="mt-4">
            {stats ? (
              <VerdictChart
                data={[
                  { verdict: "Verified", count: stats.verdicts.verified },
                  { verdict: "Partially supported", count: stats.verdicts.partially_supported },
                  { verdict: "Unsupported", count: stats.verdicts.unsupported },
                  { verdict: "Contradictory", count: stats.verdicts.contradictory },
                  { verdict: "Unverified", count: stats.verdicts.unverified },
                ]}
              />
            ) : (
              <Skeleton className="h-[200px]" />
            )}
          </div>
        </section>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <section className="panel overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Recent research</h2>
            <Link href="/history" className="text-xs text-muted hover:text-ink">
              View all
            </Link>
          </div>
          {stats?.recent.length ? (
            <ul className="divide-y divide-line/70">
              {stats.recent.map((session) => (
                <li key={session.id}>
                  <Link
                    href={session.status === "completed" ? `/research/${session.id}?tab=report` : `/research/${session.id}`}
                    className="flex items-center gap-4 px-5 py-3.5 transition hover:bg-paper-card"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm text-ink">{session.question}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-2xs text-muted">
                        <span>{DEPTH_LABELS[session.depth] ?? session.depth}</span>
                        <span>·</span>
                        <span>{session.sources_count} sources</span>
                        <span>·</span>
                        <span>{relativeTime(session.created_at)}</span>
                        {session.demo_mode && <Badge tone="warning">Demo</Badge>}
                      </div>
                    </div>
                    <div className="hidden w-24 sm:block">
                      <Progress
                        value={session.status === "completed" ? 100 : session.progress}
                        tone={session.status === "failed" ? "danger" : session.status === "completed" ? "positive" : "accent"}
                      />
                    </div>
                    <StatusPill status={session.status} />
                    <ArrowUpRight className="h-4 w-4 shrink-0 text-muted" />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <div className="p-5">
              <EmptyState
                icon={<Sparkles className="h-5 w-5" />}
                title="No research sessions yet"
                description="Start with a question and the agent team will plan, research and verify it."
                action={
                  <Link href="/research/new" className="btn-primary">
                    <Plus className="h-4 w-4" /> Start your first session
                  </Link>
                }
              />
            </div>
          )}
        </section>

        <div className="space-y-4">
          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Quick start</h2>
            <p className="mt-0.5 text-xs text-muted">Jump straight into the workspace</p>
            <form
              className="mt-3 space-y-2.5"
              onSubmit={(event) => {
                event.preventDefault();
                if (!question.trim()) return;
                router.push(`/research/new?question=${encodeURIComponent(question.trim())}`);
              }}
            >
              <textarea
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                rows={3}
                placeholder="e.g. What does recent evidence say about grid-scale battery storage economics?"
                className="input resize-none"
              />
              <button type="submit" className="btn-secondary w-full" disabled={question.trim().length < 10}>
                Continue <ArrowUpRight className="h-4 w-4" />
              </button>
            </form>
          </section>

          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Frequent domains</h2>
            {stats?.domains.length ? (
              <ul className="mt-3 space-y-2">
                {stats.domains.map((domain) => (
                  <li key={domain.domain} className="flex items-center justify-between text-xs">
                    <span className="truncate text-ink-soft">{domain.domain}</span>
                    <span className="font-mono text-muted">{domain.count}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-xs text-muted">
                Domains appear here once your first sessions complete.
              </p>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
