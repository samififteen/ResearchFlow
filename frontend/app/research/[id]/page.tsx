"use client";

import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  Clock,
  FileText,
  RotateCcw,
  Search,
  Sparkles,
  Square,
  Target,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { ActivityStream } from "@/components/activity-stream";
import { AgentWorkflow } from "@/components/agent-workflow";
import { AppShell } from "@/components/app-shell";
import { AnalysisPanel, EvidencePanel } from "@/components/evidence-panel";
import { Tabs } from "@/components/interactive";
import { useRequireAuth } from "@/components/providers/auth-provider";
import { ReportPanel } from "@/components/report-panel";
import { SourcesPanel } from "@/components/sources-panel";
import { Badge, DemoBadge, EmptyState, InlineError, Skeleton, StatusPill, Progress } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useResearchStream } from "@/lib/use-research-stream";
import type { Report } from "@/lib/types";
import { cn, clockDuration, DEPTH_LABELS, formatDateTime, truncate } from "@/lib/utils";

const TAB_KEYS = ["overview", "agents", "sources", "evidence", "analysis", "report"];

function Workspace() {
  const { user, loading: authLoading } = useRequireAuth();
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const sessionId = params?.id ?? null;

  const { snapshot, setSnapshot, connected, error: streamError, refresh } = useResearchStream(sessionId);
  const [tab, setTab] = useState(() => {
    const requested = searchParams.get("tab");
    return requested && TAB_KEYS.includes(requested) ? requested : "overview";
  });
  const [report, setReport] = useState<Report | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const session = snapshot?.session;
  const reportId = session?.report_id ?? null;

  useEffect(() => {
    if (!reportId || tab !== "report") return;
    if (report?.id === reportId) return;
    let cancelled = false;
    setReportError(null);
    api.reports
      .get(sessionId as string)
      .then((data) => {
        if (!cancelled) setReport(data);
      })
      .catch((err) => {
        if (!cancelled) setReportError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, [reportId, tab, report?.id, sessionId]);

  async function cancel() {
    if (!sessionId) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.research.cancel(sessionId);
      await refresh();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function resume() {
    if (!sessionId) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.research.resume(sessionId);
      await refresh();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (authLoading || !user) {
    return (
      <AppShell title="Loading workspace">
        <Skeleton className="h-40" />
      </AppShell>
    );
  }

  if (!snapshot || !session) {
    return (
      <AppShell
        title="Research workspace"
        actions={
          <Link href="/dashboard" className="btn-ghost">
            <ArrowLeft className="h-4 w-4" /> Dashboard
          </Link>
        }
      >
        {streamError ? (
          <InlineError message={streamError} />
        ) : (
          <div className="space-y-3">
            <Skeleton className="h-32" />
            <Skeleton className="h-64" />
          </div>
        )}
      </AppShell>
    );
  }

  const isRunning = ["pending", "planning", "researching", "verifying", "analyzing", "writing", "reviewing", "revising"].includes(
    session.status,
  );
  const canResume = ["failed", "cancelled"].includes(session.status);

  return (
    <AppShell
      wide
      title={truncate(session.question, 96)}
      subtitle={
        <span className="inline-flex flex-wrap items-center gap-2">
          <span>{session.domain}</span>
          <span>·</span>
          <span>{DEPTH_LABELS[session.depth] ?? session.depth} research</span>
          <span>·</span>
          <span>{session.agent_count} research agents</span>
          {session.demo_mode && <DemoBadge />}
        </span>
      }
      actions={
        <>
          <Link href="/research/new" className="btn-secondary hidden sm:inline-flex">
            <Sparkles className="h-4 w-4" /> New
          </Link>
          {isRunning && (
            <button onClick={cancel} disabled={busy} className="btn-danger">
              <Square className="h-3.5 w-3.5" /> Cancel
            </button>
          )}
          {canResume && (
            <button onClick={resume} disabled={busy} className="btn-primary">
              <RotateCcw className="h-3.5 w-3.5" /> Resume
            </button>
          )}
          {session.status === "completed" && (
            <button onClick={() => setTab("report")} className="btn-primary">
              <FileText className="h-4 w-4" /> Open report
            </button>
          )}
        </>
      }
    >
      {(actionError || streamError) && (
        <div className="mb-4">
          <InlineError message={actionError || streamError || ""} />
        </div>
      )}

      <section className="panel mb-4 overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-4 p-5">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill status={session.status} />
              {session.quality && (
                <Badge tone={session.quality.passed ? "positive" : "warning"}>
                  <BadgeCheck className="h-3 w-3" /> QA {session.quality.score}/100
                </Badge>
              )}
              {session.iteration > 0 && <Badge tone="accent">Follow-up round {session.iteration}</Badge>}
              {connected && <Badge tone="positive" dot>Live</Badge>}
            </div>
            <h2 className="mt-3 max-w-4xl font-serif text-[1.15rem] leading-snug text-ink">
              {session.question}
            </h2>
            {session.error && (
              <p className="mt-2 flex items-start gap-2 text-xs text-danger">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {session.error}
              </p>
            )}
          </div>

          <div className="grid shrink-0 grid-cols-2 gap-x-8 gap-y-2 text-xs sm:grid-cols-4">
            {[
              { label: "Sources", value: session.sources_count, icon: <Search className="h-3 w-3" /> },
              { label: "Claims", value: session.claims_count, icon: <BadgeCheck className="h-3 w-3" /> },
              { label: "Tokens", value: session.tokens_used.toLocaleString(), icon: <Sparkles className="h-3 w-3" /> },
              {
                label: "Elapsed",
                value: clockDuration(session.started_at, session.completed_at),
                icon: <Clock className="h-3 w-3" />,
              },
            ].map((item) => (
              <div key={item.label}>
                <p className="flex items-center gap-1.5 text-2xs uppercase tracking-[0.12em] text-muted">
                  {item.icon}
                  {item.label}
                </p>
                <p className="mt-1 font-mono text-sm text-ink">{item.value}</p>
              </div>
            ))}
          </div>
        </div>
        <div className="border-t border-line px-5 py-3">
          <div className="mb-1.5 flex items-center justify-between text-2xs text-muted">
            <span className="capitalize">{session.stage?.replace("_", " ") || "queued"}</span>
            <span className="font-mono">{session.progress}%</span>
          </div>
          <Progress
            value={session.progress}
            tone={
              session.status === "failed" || session.status === "cancelled"
                ? "danger"
                : session.status === "completed"
                  ? "positive"
                  : "accent"
            }
          />
        </div>
      </section>

      <Tabs
        className="mb-4"
        value={tab}
        onChange={(key) => {
          setTab(key);
          router.replace(`/research/${sessionId}?tab=${key}`, { scroll: false });
        }}
        tabs={[
          { key: "overview", label: "Overview" },
          { key: "agents", label: "Agents", count: snapshot.agents.length },
          { key: "sources", label: "Sources", count: snapshot.sources.length },
          { key: "evidence", label: "Evidence", count: snapshot.claims.length },
          { key: "analysis", label: "Analysis" },
          { key: "report", label: "Report" },
        ]}
      />

      {tab === "overview" && (
        <div className="space-y-4">
          <AgentWorkflow session={session} agents={snapshot.agents} />
          <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
            <ActivityStream activity={snapshot.activity} connected={connected} live={isRunning} />
            <PlanCard session={session} tasks={snapshot.tasks} />
          </div>
        </div>
      )}

      {tab === "agents" && (
        <div className="panel overflow-hidden">
          <div className="border-b border-line px-5 py-4">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Agent execution log</h2>
            <p className="mt-0.5 text-xs text-muted">
              Timestamps, throughput and retries for every agent in this session
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[880px] text-left text-xs">
              <thead>
                <tr className="border-b border-line text-2xs uppercase tracking-[0.12em] text-muted">
                  <th className="px-5 py-3 font-medium">Agent</th>
                  <th className="px-4 py-3 font-medium">Current task</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Started</th>
                  <th className="px-4 py-3 font-medium">Finished</th>
                  <th className="px-4 py-3 font-medium text-right">Sources</th>
                  <th className="px-4 py-3 font-medium text-right">Claims</th>
                  <th className="px-5 py-3 font-medium text-right">Retries</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/60">
                {snapshot.agents.map((agent) => (
                  <tr key={agent.id} className="hover:bg-paper-card">
                    <td className="px-5 py-3">
                      <p className="font-medium text-ink">{agent.name}</p>
                      <p className="text-2xs uppercase tracking-wide text-muted">{agent.role}</p>
                    </td>
                    <td className="max-w-[280px] px-4 py-3 text-muted">
                      {agent.current_task ?? "—"}
                      {agent.error && <p className="mt-0.5 text-2xs text-danger">{agent.error}</p>}
                    </td>
                    <td className="px-4 py-3"><StatusPill status={agent.status} /></td>
                    <td className="px-4 py-3 font-mono text-2xs text-muted">{formatDateTime(agent.started_at)}</td>
                    <td className="px-4 py-3 font-mono text-2xs text-muted">{formatDateTime(agent.completed_at)}</td>
                    <td className="px-4 py-3 text-right font-mono text-ink-soft">{agent.sources_count}</td>
                    <td className="px-4 py-3 text-right font-mono text-ink-soft">{agent.claims_count}</td>
                    <td className="px-5 py-3 text-right font-mono text-ink-soft">{agent.retries}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "sources" && <SourcesPanel sources={snapshot.sources} />}

      {tab === "evidence" && (
        <EvidencePanel
          claims={snapshot.claims}
          counts={{
            verified: snapshot.claims.filter((claim) => claim.status === "verified").length,
            partially_supported: snapshot.claims.filter((claim) => claim.status === "partially_supported").length,
            unsupported: snapshot.claims.filter((claim) => claim.status === "unsupported").length,
            contradictory: snapshot.claims.filter((claim) => claim.status === "contradictory").length,
          }}
        />
      )}

      {tab === "analysis" && <AnalysisPanel analysis={session.analysis} />}

      {tab === "report" && (
        <>
          {reportError && (
            <div className="mb-3">
              <InlineError message={reportError} />
            </div>
          )}
          <ReportPanel
            report={report}
            running={isRunning}
            onReportChange={(updated) => {
              setReport(updated);
              setSnapshot((current) =>
                current
                  ? {
                      ...current,
                      session: {
                        ...current.session,
                        report_id: updated.id,
                        report_title: updated.title,
                      },
                    }
                  : current,
              );
            }}
          />
        </>
      )}
    </AppShell>
  );
}

function PlanCard({
  session,
  tasks,
}: {
  session: NonNullable<ReturnType<typeof useResearchStream>["snapshot"]>["session"];
  tasks: NonNullable<ReturnType<typeof useResearchStream>["snapshot"]>["tasks"];
}) {
  const plan = session.plan;
  return (
    <div className="panel overflow-hidden">
      <div className="border-b border-line px-5 py-4">
        <h2 className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
          <Target className="h-4 w-4 text-accent" /> Research plan
        </h2>
        <p className="mt-0.5 text-xs text-muted">Produced by the planner agent</p>
      </div>
      <div className="max-h-[520px] overflow-y-auto p-5">
        {!plan ? (
          <EmptyState
            icon={<Sparkles className="h-5 w-5" />}
            title="Planning in progress"
            description="Objectives and subtasks appear once the planner agent responds."
          />
        ) : (
          <>
            <p className="text-xs uppercase tracking-[0.14em] text-muted">Strategy</p>
            <p className="mt-1.5 text-xs leading-relaxed text-ink-soft">{plan.strategy}</p>

            {plan.objectives?.length > 0 && (
              <>
                <p className="mt-5 text-xs uppercase tracking-[0.14em] text-muted">Objectives</p>
                <ul className="mt-2 space-y-1.5">
                  {plan.objectives.map((objective, index) => (
                    <li key={index} className="flex gap-2 text-xs leading-relaxed text-ink-soft">
                      <span className="font-mono text-2xs text-accent-soft">{index + 1}</span>
                      {objective}
                    </li>
                  ))}
                </ul>
              </>
            )}

            <p className="mt-5 text-xs uppercase tracking-[0.14em] text-muted">
              Subtasks · {tasks.length}
            </p>
            <ul className="mt-2 space-y-2">
              {tasks.map((task) => (
                <li key={task.id} className="rounded-none border border-line bg-paper-card px-3 py-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-medium leading-relaxed text-ink">{task.title}</p>
                    <StatusPill status={task.status} />
                  </div>
                  <p className="mt-1 text-2xs leading-relaxed text-muted">{task.objective}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 font-mono text-2xs text-muted">
                    {task.agent_name && <span className="text-muted">{task.agent_name}</span>}
                    <span>{task.sources_found} sources</span>
                    {task.iteration > 1 && <Badge tone="accent">round {task.iteration}</Badge>}
                  </div>
                </li>
              ))}
              {tasks.length === 0 && <li className="text-xs text-muted">No subtasks yet.</li>}
            </ul>

            {plan.risks?.length > 0 && (
              <>
                <p className="mt-5 text-xs uppercase tracking-[0.14em] text-muted">Known risks</p>
                <ul className="mt-2 space-y-1.5">
                  {plan.risks.map((risk, index) => (
                    <li key={index} className="flex gap-2 text-2xs leading-relaxed text-muted">
                      <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-caution" />
                      {risk}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </>
        )}
        <div className="mt-5 flex items-center gap-2 border-t border-line pt-3">
          <Link
            href={cn("/research", session.id, "?tab=report")}
            className="text-2xs text-accent-soft hover:underline"
          >
            <span className="inline-flex items-center gap-1">
              View report <ArrowRight className="h-3 w-3" />
            </span>
          </Link>
          <Link href="/history" className="ml-auto text-2xs text-muted hover:text-ink-soft">
            All sessions
          </Link>
        </div>
      </div>
    </div>
  );
}

export default function ResearchWorkspacePage() {
  return (
    <Suspense fallback={<div className="p-6"><Skeleton className="h-40" /></div>}>
      <Workspace />
    </Suspense>
  );
}
