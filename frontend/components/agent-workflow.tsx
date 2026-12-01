"use client";

import { motion } from "framer-motion";
import {
  BadgeCheck,
  Bot,
  FileText,
  GitBranch,
  ScanSearch,
  ShieldCheck,
  SplitSquareVertical,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { Badge, Progress, StatusPill } from "@/components/ui";
import type { Agent, ResearchSession } from "@/lib/types";
import { cn, clockDuration, STATUS_LABELS } from "@/lib/utils";

type Stage = {
  key: string;
  label: string;
  role: Agent["role"];
  icon: LucideIcon;
  caption: string;
};

const STAGES: Stage[] = [
  { key: "planning", label: "Plan", role: "planner", icon: GitBranch, caption: "Decompose question" },
  { key: "researching", label: "Research", role: "researcher", icon: ScanSearch, caption: "Parallel retrieval" },
  { key: "verifying", label: "Verify", role: "verifier", icon: BadgeCheck, caption: "Claim vs passage" },
  { key: "analyzing", label: "Analyse", role: "critic", icon: SplitSquareVertical, caption: "Contradictions & gaps" },
  { key: "writing", label: "Write", role: "writer", icon: FileText, caption: "Citation-grounded draft" },
  { key: "reviewing", label: "Assure", role: "qa", icon: ShieldCheck, caption: "Quality gate" },
];

function stageStatus(agents: Agent[], role: Agent["role"]): string {
  const matching = agents.filter((agent) => agent.role === role);
  if (!matching.length) return "pending";
  if (matching.some((agent) => agent.status === "running")) return "running";
  if (matching.some((agent) => agent.status === "failed")) return "failed";
  if (matching.some((agent) => agent.status === "requires_review")) return "requires_review";
  if (matching.every((agent) => agent.status === "completed")) return "completed";
  return "pending";
}

export function AgentWorkflow({
  session,
  agents,
}: {
  session: ResearchSession;
  agents: Agent[];
}) {
  const currentIndex = STAGES.findIndex((stage) => stageStatus(agents, stage.role) === "running");

  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
        <div>
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Agent workflow</h2>
          <p className="mt-0.5 text-xs text-muted">
            Orchestrated by a LangGraph state machine · {agents.length} agents
          </p>
        </div>
        <div className="flex items-center gap-2">
          {session.iteration > 0 && <Badge tone="accent">Follow-up round {session.iteration}</Badge>}
          <StatusPill status={session.status} />
        </div>
      </div>

      <div className="px-4 py-6 sm:px-6">
        <div className="relative">
          <div className="absolute left-4 right-4 top-[26px] hidden h-px bg-line-strong md:block" />
          <div className="grid gap-3 md:grid-cols-6 md:gap-2">
            {STAGES.map((stage, index) => {
              const status = stageStatus(agents, stage.role);
              const isCurrent = index === currentIndex;
              const done = status === "completed";
              return (
                <motion.div
                  key={stage.key}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.04, duration: 0.25 }}
                  className="relative flex gap-3 md:flex-col md:items-center md:gap-2 md:text-center"
                >
                  <div className="relative z-10 shrink-0">
                    <div
                      className={cn(
                        "grid h-[52px] w-[52px] place-items-center rounded-none border transition-colors",
                        isCurrent
                          ? "border-accent/60 bg-accent/[0.12] text-accent-soft"
                          : done
                            ? "border-positive/40 bg-positive/[0.08] text-positive"
                            : status === "failed"
                              ? "border-danger/40 bg-danger/[0.08] text-danger"
                              : "border-line bg-paper-raised text-muted",
                      )}
                    >
                      <stage.icon className="h-[18px] w-[18px]" />
                    </div>

                  </div>
                  <div className="min-w-0 md:mt-1">
                    <p
                      className={cn(
                        "text-xs font-semibold",
                        done || isCurrent ? "text-ink" : "text-muted",
                      )}
                    >
                      {stage.label}
                    </p>
                    <p className="mt-0.5 text-2xs text-muted">{stage.caption}</p>
                    <p
                      className={cn(
                        "mt-1 font-mono text-2xs",
                        isCurrent ? "text-accent-soft" : done ? "text-positive" : "text-muted",
                      )}
                    >
                      {STATUS_LABELS[status] ?? status}
                    </p>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-none border border-line bg-paper-card px-4 py-3">
          <div className="flex items-center gap-2 text-xs text-ink-soft">
            <Bot className="h-3.5 w-3.5 text-accent" />
            <span className="font-medium">Orchestrator</span>
            <span className="text-muted">· shared state &amp; evidence bus</span>
          </div>
          <div className="ml-auto flex items-center gap-4 font-mono text-2xs text-muted">
            <span>{session.sources_count} sources</span>
            <span>{session.claims_count} claims</span>
            <span>{session.tokens_used.toLocaleString()} tokens</span>
            <span>{clockDuration(session.started_at, session.completed_at)}</span>
          </div>
        </div>

        <div className="mt-4">
          <div className="mb-1.5 flex items-center justify-between text-2xs text-muted">
            <span>{session.stage || "queued"}</span>
            <span className="font-mono">{session.progress}%</span>
          </div>
          <Progress
            value={session.progress}
            tone={session.status === "failed" ? "danger" : session.status === "completed" ? "positive" : "accent"}
          />
        </div>
      </div>

      <div className="grid gap-px border-t border-line bg-line/60 sm:grid-cols-2 lg:grid-cols-3">
        {agents.map((agent) => (
          <div key={agent.id} className="bg-paper-card p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-ink">{agent.name}</p>
                <p className="truncate text-2xs uppercase tracking-[0.12em] text-muted">{agent.role}</p>
              </div>
              <StatusPill status={agent.status} />
            </div>
            <p className="mt-2 line-clamp-2 min-h-[32px] text-2xs leading-relaxed text-muted">
              {agent.current_task ?? "Waiting to start"}
            </p>
            <div className="mt-2 flex items-center gap-3 font-mono text-2xs text-muted">
              <span>{agent.sources_count} src</span>
              <span>{agent.claims_count} clm</span>
              {agent.retries > 0 && <span className="text-caution">{agent.retries} retries</span>}
            </div>
            {agent.error && (
              <p className="mt-2 line-clamp-2 text-2xs text-danger">{agent.error}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
