"use client";

import {
  AlertTriangle,
  BadgeCheck,
  CheckCircle2,
  CircleDot,
  FileText,
  GitBranch,
  Play,
  Search,
  ShieldCheck,
  Square,
} from "lucide-react";
import { useEffect, useRef } from "react";

import { Badge } from "@/components/ui";
import type { ActivityEvent } from "@/lib/types";
import { cn, relativeTime } from "@/lib/utils";

const EVENT_ICONS: Record<string, typeof CircleDot> = {
  session_started: Play,
  session_completed: CheckCircle2,
  session_cancelled: Square,
  plan_created: GitBranch,
  agent_started: Play,
  task_created: GitBranch,
  task_completed: CheckCircle2,
  source_found: Search,
  claim_extracted: FileText,
  claim_verified: BadgeCheck,
  verification_progress: BadgeCheck,
  report_generated: FileText,
  qa_completed: ShieldCheck,
  revision_requested: AlertTriangle,
  analysis_completed: CircleDot,
  warning: AlertTriangle,
  error: AlertTriangle,
};

export function ActivityStream({
  activity,
  connected,
  live,
}: {
  activity: ActivityEvent[];
  connected: boolean;
  live: boolean;
}) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (live) bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [activity.length, live]);

  return (
    <div className="panel flex h-[420px] flex-col overflow-hidden lg:h-[620px]">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <div>
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Activity stream</h2>
          <p className="mt-0.5 text-xs text-muted">Server-sent events from the orchestrator</p>
        </div>
        <Badge tone={connected ? "positive" : "neutral"} dot>
          {connected ? "Live" : "Idle"}
        </Badge>
      </div>

      <div className="flex-1 overflow-y-auto px-2 py-2">
        {activity.length === 0 ? (
          <div className="flex h-full items-center justify-center px-6 text-center text-xs text-muted">
            Agent activity will appear here as soon as the session starts.
          </div>
        ) : (
          <ol className="space-y-0.5">
            {activity.map((event) => {
              const Icon = EVENT_ICONS[event.event_type] ?? CircleDot;
              const isWarning = event.level === "warning";
              const isError = event.level === "error";
              return (
                <li
                  key={event.id}
                  className={cn(
                    "flex gap-3 rounded-none px-3 py-2 transition hover:bg-paper-card",
                    isError && "bg-danger/[0.05]",
                  )}
                >
                  <span
                    className={cn(
                      "mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md border",
                      isError
                        ? "border-danger/30 bg-danger/10 text-danger"
                        : isWarning
                          ? "border-caution/30 bg-caution/10 text-caution"
                          : "border-line bg-paper-card text-accent-soft",
                    )}
                  >
                    <Icon className="h-3 w-3" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs leading-relaxed text-ink-soft">{event.message}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-2xs text-muted">
                      {event.agent_name && (
                        <span className="font-medium text-muted">
                          {event.agent_name}
                          {event.agent_role ? ` · ${event.agent_role}` : ""}
                        </span>
                      )}
                      <span className="font-mono">{relativeTime(event.created_at)}</span>
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
