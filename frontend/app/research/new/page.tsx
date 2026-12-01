"use client";

import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  BadgeCheck,
  Check,
  Gauge,
  Info,
  Minus,
  Plus,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";

import { AppShell, useProviders } from "@/components/app-shell";
import { useRequireAuth } from "@/components/providers/auth-provider";
import { Badge, InlineError, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Depth, MetaInfo, UserSettings } from "@/lib/types";
import { cn, durationLabel } from "@/lib/utils";

const SOURCE_OPTIONS = [
  "Peer-reviewed papers",
  "Government data",
  "Technical documentation",
  "Industry reports",
  "Reputable news",
  "Academic preprints",
  "Standards & regulation",
];

const DEPTH_DETAILS: Record<Depth, { title: string; blurb: string; agents: string; eta: string }> = {
  quick: {
    title: "Quick",
    blurb: "Two agents, fast pass, no QA revision loop. Good for orientation.",
    agents: "2 agents",
    eta: "~1 min",
  },
  standard: {
    title: "Standard",
    blurb: "Three agents, verification plus one quality-assurance revision.",
    agents: "3 agents",
    eta: "~2 min",
  },
  deep: {
    title: "Deep",
    blurb: "Four agents, follow-up research rounds and two QA revisions.",
    agents: "4 agents",
    eta: "~4 min",
  },
};

const EXAMPLES = [
  "How effective is retrieval-augmented generation at reducing hallucination in production systems?",
  "What does the evidence say about four-day work weeks and productivity?",
  "How are cities adapting building codes for extreme heat?",
];

function NewResearchForm() {
  const { user } = useRequireAuth();
  const providers = useProviders();
  const router = useRouter();
  const params = useSearchParams();

  const [question, setQuestion] = useState(params.get("question") ?? "");
  const [depth, setDepth] = useState<Depth>("standard");
  const [agents, setAgents] = useState(3);
  const [sources, setSources] = useState<string[]>([]);
  const [budget, setBudget] = useState(300);
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [meta, setMeta] = useState<MetaInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!user) return;
    void Promise.all([api.settings.get(), api.meta()])
      .then(([settingsResponse, metaResponse]) => {
        setSettings(settingsResponse.settings);
        setMeta(metaResponse);
        setDepth(settingsResponse.settings.default_depth);
        setAgents(settingsResponse.settings.default_agent_count);
        setBudget(settingsResponse.settings.default_time_budget);
        setSources(settingsResponse.settings.preferred_sources ?? []);
      })
      .catch(() => undefined);
  }, [user]);

  const maxAgents = Math.min(providers?.max_agents ?? 6, 6);
  const selectedDepth = DEPTH_DETAILS[depth];
  const canSubmit = question.trim().length >= 10 && !submitting;

  const budgetOptions = useMemo(() => [120, 180, 300, 480, 600], []);

  function toggleSource(source: string) {
    setSources((current) =>
      current.includes(source) ? current.filter((item) => item !== source) : [...current, source].slice(0, 8),
    );
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setError(null);
    setSubmitting(true);
    try {
      const session = await api.research.start({
        question: question.trim(),
        depth,
        agent_count: agents,
        preferred_sources: sources,
        time_budget_seconds: budget,
        llm_model: settings?.llm_model ?? null,
      });
      router.push(`/research/${session.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <AppShell
      title="New research session"
      subtitle="Configure the question, depth and agent team"
      actions={
        <Link href="/history" className="btn-ghost">
          History
        </Link>
      }
    >
      <form onSubmit={submit} className="grid gap-4 lg:grid-cols-[1.55fr_1fr]">
        <div className="space-y-4">
          <section className="panel p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Research question</h2>
              <span className="font-mono text-2xs text-muted">{question.trim().length} / 2000</span>
            </div>
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value.slice(0, 2000))}
              rows={5}
              placeholder="Describe what you want to find out. A specific, answerable question produces the strongest plan."
              className="input mt-3 resize-none text-[15px] leading-relaxed"
            />
            <div className="mt-3 flex flex-wrap gap-1.5">
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setQuestion(example)}
                  className="chip max-w-full truncate text-left transition hover:border-accent/40 hover:text-ink"
                >
                  <Sparkles className="h-3 w-3 text-accent" />
                  <span className="truncate">{example}</span>
                </button>
              ))}
            </div>
          </section>

          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Research depth</h2>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {(Object.keys(DEPTH_DETAILS) as Depth[]).map((key) => {
                const item = DEPTH_DETAILS[key];
                const active = depth === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setDepth(key);
                      setAgents(DEPTH_DETAILS[key] === DEPTH_DETAILS.quick ? 2 : key === "deep" ? 4 : 3);
                      setBudget(key === "quick" ? 120 : key === "deep" ? 480 : 300);
                    }}
                    className={cn(
                      "rounded-none border px-4 py-3.5 text-left transition",
                      active
                        ? "border-accent/50 bg-accent/[0.08]"
                        : "border-line bg-paper-card hover:border-line-strong",
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className={cn("text-sm font-semibold", active ? "text-ink" : "text-ink")}>
                        {item.title}
                      </span>
                      {active && <Check className="h-3.5 w-3.5 text-accent" />}
                    </div>
                    <p className="mt-1.5 text-2xs leading-relaxed text-muted">{item.blurb}</p>
                    <p className="mt-2 font-mono text-2xs text-muted">
                      {item.agents} · {item.eta}
                    </p>
                  </button>
                );
              })}
            </div>
          </section>

          <section className="panel p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Research agents</h2>
              <Badge tone="accent">{agents} research agents</Badge>
            </div>
            <p className="mt-1 text-xs text-muted">
              Each agent owns one subtask. More agents means broader coverage, more sources and a
              longer run.
            </p>
            <div className="mt-4 flex items-center gap-4">
              <button
                type="button"
                onClick={() => setAgents((value) => Math.max(1, value - 1))}
                className="btn-secondary h-9 w-9 p-0"
                aria-label="Fewer agents"
              >
                <Minus className="h-4 w-4" />
              </button>
              <div className="flex flex-1 gap-1.5">
                {Array.from({ length: maxAgents }).map((_, index) => (
                  <button
                    key={index}
                    type="button"
                    onClick={() => setAgents(index + 1)}
                    aria-label={`${index + 1} agents`}
                    className={cn(
                      "h-1.5 flex-1 rounded-full transition",
                      index < agents ? "bg-accent" : "bg-paper-deep hover:bg-line",
                    )}
                  />
                ))}
              </div>
              <button
                type="button"
                onClick={() => setAgents((value) => Math.min(maxAgents, value + 1))}
                className="btn-secondary h-9 w-9 p-0"
                aria-label="More agents"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </section>

          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Preferred sources</h2>
            <p className="mt-1 text-xs text-muted">
              Used to shape search queries and the planner&apos;s strategy. Optional.
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {SOURCE_OPTIONS.map((source) => {
                const active = sources.includes(source);
                return (
                  <button
                    key={source}
                    type="button"
                    onClick={() => toggleSource(source)}
                    className={cn(
                      "rounded-full border px-3 py-1.5 text-xs transition",
                      active
                        ? "border-accent/50 bg-accent/10 text-ink"
                        : "border-line bg-paper-card text-muted hover:border-line-strong hover:text-ink",
                    )}
                  >
                    {active && <Check className="mr-1 inline h-3 w-3" />}
                    {source}
                  </button>
                );
              })}
            </div>
          </section>
        </div>

        <aside className="space-y-4">
          <section className="panel p-5">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Execution budget</h2>
            <p className="mt-1 text-xs text-muted">The session stops assembling new evidence after this.</p>
            <div className="mt-3 grid grid-cols-3 gap-1.5">
              {budgetOptions.map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setBudget(option)}
                  className={cn(
                    "rounded-none border px-2 py-2 font-mono text-xs transition",
                    budget === option
                      ? "border-accent/50 bg-accent/10 text-ink"
                      : "border-line bg-paper-card text-muted hover:text-ink",
                  )}
                >
                  {durationLabel(option)}
                </button>
              ))}
            </div>

            <div className="mt-5 space-y-3 border-t border-line pt-4 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-muted">Depth</span>
                <span className="text-ink">{selectedDepth.title}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Agents</span>
                <span className="text-ink">{agents} + 4 specialists</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Model</span>
                <span className="max-w-[150px] truncate font-mono text-2xs text-ink-soft">
                  {meta?.providers.llm_model ?? "…"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Search</span>
                <span className="font-mono text-2xs text-ink-soft">
                  {meta?.providers.search_provider ?? "…"}
                </span>
              </div>
            </div>

            {providers?.demo_mode && (
              <div className="mt-4 rounded-none border border-caution/25 bg-caution/[0.06] px-3 py-2.5 text-2xs leading-relaxed text-caution">
                Demo mode: this run uses labelled sample providers, not live web results.
              </div>
            )}

            <AnimatePresence>
              {error && (
                <motion.div
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="mt-4"
                >
                  <InlineError message={error} />
                </motion.div>
              )}
            </AnimatePresence>

            <button type="submit" disabled={!canSubmit} className="btn-primary mt-4 w-full py-3">
              {submitting ? (
                <>
                  <Spinner /> Starting agents…
                </>
              ) : (
                <>
                  Start research <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
            {!canSubmit && !submitting && (
              <p className="mt-2 text-center text-2xs text-muted">
                Enter at least 10 characters to start.
              </p>
            )}
          </section>

          <section className="panel p-5">
            <h2 className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
              <Gauge className="h-4 w-4 text-accent" /> What happens next
            </h2>
            <ol className="mt-3 space-y-3">
              {[
                "Planner agent builds objectives and subtasks.",
                "Research agents search, fetch and extract in parallel.",
                "Verifier checks every claim against its cited passage.",
                "Critical analysis finds contradictions and gaps.",
                "Report agent writes, QA audits, and you review.",
              ].map((step, index) => (
                <li key={step} className="flex gap-3 text-xs text-muted">
                  <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border border-line bg-paper-card font-mono text-2xs text-accent-soft">
                    {index + 1}
                  </span>
                  {step}
                </li>
              ))}
            </ol>
            <p className="mt-4 flex items-start gap-2 border-t border-line pt-3 text-2xs text-muted">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              You can cancel at any time. Retrieved pages are treated as untrusted data and cannot
              change agent roles.
            </p>
            <p className="mt-2 flex items-center gap-2 text-2xs text-muted">
              <BadgeCheck className="h-3.5 w-3.5 text-positive" />
              Citations are rebuilt from stored sources, never invented.
            </p>
          </section>
        </aside>
      </form>
    </AppShell>
  );
}

export default function NewResearchPage() {
  return (
    <Suspense fallback={null}>
      <NewResearchForm />
    </Suspense>
  );
}
