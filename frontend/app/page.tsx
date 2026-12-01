import Link from "next/link";

import { Logo } from "@/components/logo";

const NAV = [
  { href: "#method", label: "Method" },
  { href: "#bench", label: "Apparatus" },
  { href: "#evidence", label: "Evidence" },
  { href: "#report", label: "The report" },
];

const AGENTS = [
  {
    no: "01",
    name: "Atlas",
    role: "Planner",
    body: "Reads the question, fixes the scope and splits it into independent subtasks with their own keywords.",
    out: "Plan · subtasks",
  },
  {
    no: "02",
    name: "Scout",
    role: "Researcher",
    body: "Searches one subtask at a time, fetches the pages, and records what each source actually says.",
    out: "Sources · findings",
  },
  {
    no: "03",
    name: "Verity",
    role: "Verifier",
    body: "Compares each claim with the passage it cites and records whether the passage supports it.",
    out: "Verdicts · reasons",
  },
  {
    no: "04",
    name: "Cassian",
    role: "Critic",
    body: "Looks across the sources for disagreement, thin evidence and questions that were never answered.",
    out: "Gaps · contradictions",
  },
  {
    no: "05",
    name: "Quill",
    role: "Writer",
    body: "Drafts from verified claims only, with numbered citations that resolve to stored sources.",
    out: "Report · references",
  },
  {
    no: "06",
    name: "Sentinel",
    role: "Reviewer",
    body: "Audits citations, structure and repetition, then sends the draft back if it does not hold up.",
    out: "Score · revisions",
  },
];

const PASSES = [
  {
    no: "01",
    title: "Scope",
    body: "The question becomes objectives, a strategy and one subtask per research agent.",
    gate: "Written to the plan record",
  },
  {
    no: "02",
    title: "Collect",
    body: "Agents search, fetch and extract. Near-duplicate pages are dropped before anything is read.",
    gate: "Source stored with retrieval date",
  },
  {
    no: "03",
    title: "Test",
    body: "Every claim is checked against its cited passage and given a verdict, not a hunch.",
    gate: "Unsupported claims excluded",
  },
  {
    no: "04",
    title: "Challenge",
    body: "The critic compares sources, records where they disagree and can commission another round.",
    gate: "Bounded by a retry limit",
  },
  {
    no: "05",
    title: "Write",
    body: "The draft is written from the surviving evidence, with references rebuilt from the database.",
    gate: "Unresolvable citations removed",
  },
  {
    no: "06",
    title: "Review",
    body: "A separate pass reads the finished draft for citation integrity and completeness.",
    gate: "One revision allowed",
  },
];

const CLAIMS = [
  {
    no: "01",
    verdict: "Verified",
    tone: "positive",
    sources: "1",
    text: "Reported effect sizes cluster between a 9% and 14% improvement on the measured outcome.",
    why: "The cited passage states the same interval and the same outcome measure, and no other retrieved source contradicts it.",
  },
  {
    no: "02",
    verdict: "Partially supported",
    tone: "caution",
    sources: "1, 3",
    text: "Adoption estimates for the practice range from 38% to 52% of eligible organisations.",
    why: "Both figures appear, but the passage attributes the spread to differing definitions of adoption. The range is reported; a single figure is not.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-paper">
      <header className="sticky top-0 z-40 border-b border-ink bg-paper">
        <div className="mx-auto flex max-w-[1180px] items-center justify-between gap-6 px-5 py-3.5">
          <div className="flex items-baseline gap-4">
            <Logo />
            <span className="hidden font-mono text-[10px] uppercase tracking-[0.18em] text-muted md:inline">
              Working papers, not summaries
            </span>
          </div>
          <nav className="hidden items-center gap-6 md:flex">
            {NAV.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="font-mono text-[10px] uppercase tracking-[0.14em] text-ink-soft transition-colors hover:text-accent"
              >
                {item.label}
              </a>
            ))}
          </nav>
          <div className="flex items-center gap-4">
            <Link
              href="/login"
              className="hidden font-mono text-[10px] uppercase tracking-[0.14em] text-ink-soft hover:text-ink sm:inline"
            >
              Sign in
            </Link>
            <Link href="/signup" className="btn-primary !px-3.5 !py-2">
              Start a session
            </Link>
          </div>
        </div>
      </header>

      {/* ---------- opening spread ---------- */}
      <section className="mx-auto max-w-[1180px] px-5 pt-14 sm:pt-20">
        <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
          <div className="lg:col-span-7">
            <div className="rule-label">
              <span className="h-px w-10 bg-ink" />
              <span>Vol. 1 &nbsp;/&nbsp; Multi-agent research</span>
            </div>

            <h1 className="mt-6 text-[2.85rem] leading-[1.03] tracking-[-0.02em] text-ink sm:text-[4.1rem]">
              Research that arrives
              <br />
              with its{" "}
              <em className="italic text-accent">evidence</em>.
            </h1>

            <p className="mt-6 max-w-[36rem] font-serif text-[1.15rem] leading-[1.6] text-ink-soft">
              Ask a question. Six specialist agents scope the work, read the sources, test every claim
              against the passage that supports it, and write the report. You keep the answer and the
              paper trail behind it.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3">
              <Link href="/signup" className="btn-primary">
                Open a workspace
              </Link>
              <a
                href="#method"
                className="border-b border-line-strong pb-0.5 font-mono text-[10px] uppercase tracking-[0.14em] text-ink-soft transition-colors hover:border-accent hover:text-accent"
              >
                Read the method
              </a>
            </div>

            <dl className="mt-12 grid grid-cols-3 border-t border-ink">
              {[
                { k: "Agents", v: "Six" },
                { k: "Evidence", v: "Per claim" },
                { k: "Export", v: "PDF · MD · JSON" },
              ].map((item, index) => (
                <div
                  key={item.k}
                  className={
                    index === 0
                      ? "pt-3"
                      : "border-l border-line pt-3 pl-4 sm:pl-5"
                  }
                >
                  <dt className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                    {item.k}
                  </dt>
                  <dd className="mt-1.5 font-serif text-lg text-ink">{item.v}</dd>
                </div>
              ))}
            </dl>
          </div>

          {/* specimen of a session, presented as a printed form */}
          <div className="lg:col-span-5">
            <div className="border border-ink bg-paper-card">
              <div className="flex items-baseline justify-between border-b border-line px-4 py-2.5">
                <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                  Specimen &nbsp;/&nbsp; session 4a94
                </span>
                <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-accent">
                  In progress
                </span>
              </div>

              <div className="px-4 pb-4 pt-3.5">
                <p className="font-serif text-[1.02rem] leading-snug text-ink">
                  How do urban heat islands affect electricity demand in dense cities?
                </p>
                <p className="mt-1.5 font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
                  Deep &nbsp;·&nbsp; 4 researchers &nbsp;·&nbsp; 15 sources
                </p>
              </div>

              <table className="w-full border-t border-line text-left">
                <thead>
                  <tr className="border-b border-line">
                    <th className="px-4 py-1.5 font-mono text-[9px] font-normal uppercase tracking-[0.16em] text-muted">
                      Agent
                    </th>
                    <th className="py-1.5 font-mono text-[9px] font-normal uppercase tracking-[0.16em] text-muted">
                      Pass
                    </th>
                    <th className="px-4 py-1.5 text-right font-mono text-[9px] font-normal uppercase tracking-[0.16em] text-muted">
                      State
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { name: "Atlas", pass: "Scope", state: "Done", tone: "text-positive" },
                    { name: "Scout", pass: "Collect", state: "Reading 6/9", tone: "text-accent" },
                    { name: "Verity", pass: "Test", state: "Queued", tone: "text-muted" },
                    { name: "Cassian", pass: "Challenge", state: "Queued", tone: "text-muted" },
                    { name: "Quill", pass: "Write", state: "Not started", tone: "text-muted" },
                  ].map((row) => (
                    <tr key={row.name} className="border-b border-line/70 last:border-b-0">
                      <td className="px-4 py-2 font-serif text-[0.95rem] text-ink">{row.name}</td>
                      <td className="py-2 text-[13px] text-ink-soft">{row.pass}</td>
                      <td
                        className={`px-4 py-2 text-right font-mono text-[10px] uppercase tracking-[0.1em] ${row.tone}`}
                      >
                        {row.state}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="border-t border-ink px-4 py-3">
                <div className="relative">
                  <div className="h-px w-full bg-line" />
                  <div className="absolute left-0 top-0 h-px w-[54%] bg-accent" />
                </div>
                <div className="mt-2 flex items-center justify-between font-mono text-[9px] uppercase tracking-[0.14em] text-muted">
                  <span>Pass 3 of 6</span>
                  <span>00:42 elapsed</span>
                </div>
              </div>
            </div>
            <p className="mt-2.5 font-mono text-[9px] uppercase tracking-[0.12em] text-muted">
              Sample state, drawn from the demo provider
            </p>
          </div>
        </div>
      </section>

      {/* ---------- method ---------- */}
      <section id="method" className="mt-20 border-t border-ink">
        <div className="mx-auto max-w-[1180px] px-5 py-14">
          <div className="grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <div className="rule-label">
                <span className="text-accent">01</span>
                <span className="h-px flex-1 bg-line" />
                <span>Method</span>
              </div>
              <h2 className="mt-4 text-[2.1rem] leading-[1.1] text-ink sm:text-[2.5rem]">
                Six passes,
                <br />
                each with a gate.
              </h2>
              <p className="mt-4 max-w-sm text-[14px] leading-relaxed text-ink-soft">
                The pipeline is a state machine, not a single prompt. Work can return for another
                round, but every loop has a ceiling so a session always finishes.
              </p>
            </div>

            <ol className="lg:col-span-8">
              {PASSES.map((pass) => (
                <li
                  key={pass.no}
                  className="grid grid-cols-[2.5rem_1fr] gap-x-4 border-t border-line py-4 transition-colors hover:bg-paper-card sm:grid-cols-[3rem_10rem_1fr]"
                >
                  <span className="font-mono text-[11px] text-accent">{pass.no}</span>
                  <h3 className="text-[1.15rem] text-ink">{pass.title}</h3>
                  <div className="col-span-2 mt-1 sm:col-span-1 sm:mt-0">
                    <p className="max-w-lg text-[13.5px] leading-relaxed text-ink-soft">{pass.body}</p>
                    <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.14em] text-muted">
                      {pass.gate}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* ---------- apparatus: inverted plate ---------- */}
      <section id="bench" className="bg-ink text-paper">
        <div className="mx-auto max-w-[1180px] px-5 py-14">
          <div className="flex flex-wrap items-baseline justify-between gap-4 border-b border-paper/25 pb-4">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-paper/50">
                02 &nbsp;/&nbsp; Apparatus
              </p>
              <h2 className="mt-3 text-[2.1rem] leading-tight text-paper sm:text-[2.5rem]">
                Six agents, one evidence trail
              </h2>
            </div>
            <p className="max-w-sm text-[13.5px] leading-relaxed text-paper/65">
              Each agent has one job and writes its own record. Researchers never see each other&apos;s
              work; the orchestrator merges findings and keeps every source attached to the claim it
              supports.
            </p>
          </div>

          <div className="mt-2">
            <div className="hidden grid-cols-[3rem_7rem_1fr_11rem] gap-4 border-b border-paper/20 py-2 font-mono text-[9px] uppercase tracking-[0.16em] text-paper/45 sm:grid">
              <span>No.</span>
              <span>Agent</span>
              <span>Responsibility</span>
              <span>Writes</span>
            </div>
            {AGENTS.map((agent) => (
              <div
                key={agent.no}
                className="group grid grid-cols-[2.5rem_1fr] gap-x-4 gap-y-1 border-b border-paper/15 py-4 transition-colors hover:bg-paper/[0.04] sm:grid-cols-[3rem_7rem_1fr_11rem] sm:items-baseline sm:gap-y-0"
              >
                <span className="font-mono text-[10px] text-paper/40">{agent.no}</span>
                <div className="sm:contents">
                  <div>
                    <p className="font-serif text-[1.12rem] text-paper">{agent.name}</p>
                    <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-paper/45">
                      {agent.role}
                    </p>
                  </div>
                  <p className="col-span-2 mt-1 text-[13px] leading-relaxed text-paper/70 sm:col-span-1 sm:mt-0 sm:pr-6">
                    {agent.body}
                  </p>
                  <p className="col-span-2 font-mono text-[9.5px] uppercase tracking-[0.1em] text-paper/45 sm:col-span-1">
                    {agent.out}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- evidence ---------- */}
      <section id="evidence" className="border-t border-ink">
        <div className="mx-auto max-w-[1180px] px-5 py-14">
          <div className="grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <div className="rule-label">
                <span className="text-accent">03</span>
                <span className="h-px flex-1 bg-line" />
                <span>Evidence</span>
              </div>
              <h2 className="mt-4 text-[2.1rem] leading-[1.1] text-ink sm:text-[2.5rem]">
                Verdicts with
                <br />
                their reasons.
              </h2>
              <p className="mt-4 max-w-sm text-[14px] leading-relaxed text-ink-soft">
                A verdict is a judgement about a retrieved passage, not a probability. The record has
                to say which passage was compared and what the comparison showed.
              </p>
              <ul className="mt-6 space-y-3">
                {[
                  "Claims without a supporting passage never reach the findings.",
                  "Conflicting figures are kept as contradictions, not smoothed away.",
                  "Every reference number resolves to a stored source and a retrieval date.",
                ].map((item) => (
                  <li key={item} className="flex gap-3 border-t border-line pt-3 text-[13px] leading-relaxed text-ink-soft">
                    <span className="mt-[7px] h-1 w-1 shrink-0 bg-accent" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            <div className="lg:col-span-8">
              {CLAIMS.map((claim) => (
                <article key={claim.no} className="border-t border-ink py-5">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                      Claim {claim.no}
                    </span>
                    <div className="flex items-center gap-3">
                      <span
                        className={`font-mono text-[10px] uppercase tracking-[0.12em] ${
                          claim.tone === "positive" ? "text-positive" : "text-caution"
                        }`}
                      >
                        {claim.verdict}
                      </span>
                      <span className="font-mono text-[10px] text-muted">[{claim.sources}]</span>
                    </div>
                  </div>
                  <p className="mt-3 font-serif text-[1.2rem] leading-snug text-ink">{claim.text}</p>
                  <p className="mt-2.5 max-w-2xl text-[13px] leading-relaxed text-ink-soft">
                    {claim.why}
                  </p>
                </article>
              ))}
              <p className="border-t border-line pt-3 font-mono text-[9px] uppercase tracking-[0.12em] text-muted">
                Specimen records. Live sessions show the passage that was compared.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* ---------- the report ---------- */}
      <section id="report" className="border-t border-ink bg-paper-raised">
        <div className="mx-auto max-w-[1180px] px-5 py-14">
          <div className="flex flex-wrap items-baseline justify-between gap-4">
            <div>
              <div className="rule-label">
                <span className="text-accent">04</span>
                <span className="h-px w-10 bg-line" />
                <span>Output</span>
              </div>
              <h2 className="mt-4 text-[2.1rem] leading-[1.1] text-ink sm:text-[2.5rem]">
                The report is the artefact.
              </h2>
            </div>
            <p className="max-w-sm text-[13.5px] leading-relaxed text-ink-soft">
              A full working paper: summary, findings, the analysis that shaped them, limitations, and
              a reference list built from stored sources.
            </p>
          </div>

          <div className="mt-8 grid gap-8 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <div className="border border-ink bg-paper px-6 py-7 sm:px-10 sm:py-9">
                <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted">
                  ResearchFlow &nbsp;·&nbsp; Working paper &nbsp;·&nbsp; v2
                </p>
                <h3 className="mt-4 text-[1.7rem] leading-tight text-ink sm:text-[2rem]">
                  Urban heat islands and peak electricity demand
                </h3>
                <p className="mt-3 font-serif text-[15px] leading-relaxed text-ink-soft italic">
                  A review of 21 sources on how surface temperature amplifies cooling load in dense
                  city districts.
                </p>
                <div className="my-5 h-px w-full bg-line" />
                <p className="font-serif text-[14.5px] leading-[1.72] text-ink">
                  Measured cooling demand rises with the intensity of the urban heat island, though the
                  size of the effect depends on building stock and grid mix.<sup className="text-accent">[1]</sup>{" "}
                  Estimates from mid-latitude cities cluster between a 4% and 9% increase in peak load
                  per additional degree of surface warming.<sup className="text-accent">[2]</sup> Two
                  studies disagree on whether adaptive measures reduce that figure, and both are
                  reported below.
                </p>
                <div className="mt-6 border-t border-line pt-3">
                  <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted">
                    References
                  </p>
                  <ol className="mt-2 space-y-1 font-mono text-[10px] leading-relaxed text-ink-soft">
                    <li>1. Santamouris, M. et al. — Energy and Buildings, 2021.</li>
                    <li>2. IEA — Cooling demand in cities, 2023.</li>
                  </ol>
                </div>
              </div>
            </div>

            <div className="lg:col-span-4">
              <div className="border-t border-ink pt-3">
                <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                  Format
                </p>
                <ul className="mt-2 space-y-1.5 text-[13px] text-ink-soft">
                  <li className="flex justify-between border-b border-line pb-1.5">
                    <span>Markdown</span>
                    <span className="font-mono text-[10px] text-muted">.md</span>
                  </li>
                  <li className="flex justify-between border-b border-line pb-1.5">
                    <span>JSON, with evidence</span>
                    <span className="font-mono text-[10px] text-muted">.json</span>
                  </li>
                  <li className="flex justify-between border-b border-line pb-1.5">
                    <span>Typeset PDF</span>
                    <span className="font-mono text-[10px] text-muted">.pdf</span>
                  </li>
                </ul>
                <p className="mt-4 text-[12.5px] leading-relaxed text-muted">
                  Versions are kept. A human edit creates a new revision rather than overwriting the
                  agent&apos;s draft, and any report can be shared by read-only link.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ---------- close ---------- */}
      <section className="border-t border-ink">
        <div className="mx-auto max-w-[1180px] px-5 py-16 text-center">
          <h2 className="mx-auto max-w-2xl text-[2.2rem] leading-[1.12] text-ink sm:text-[2.9rem]">
            Bring a question.
            <br />
            Leave with the file.
          </h2>
          <div className="mt-7 flex flex-wrap items-center justify-center gap-x-6 gap-y-3">
            <Link href="/signup" className="btn-primary">
              Open a workspace
            </Link>
            <Link href="/login" className="btn-secondary">
              Sign in
            </Link>
          </div>
          <p className="mx-auto mt-6 max-w-md font-mono text-[9.5px] uppercase leading-relaxed tracking-[0.12em] text-muted">
            Runs locally with sample providers until you add an LLM and a search key
          </p>
        </div>
      </section>

      <footer className="border-t border-ink bg-paper">
        <div className="mx-auto max-w-[1180px] px-5 py-10">
          <div className="grid gap-8 sm:grid-cols-12">
            <div className="sm:col-span-5">
              <Logo />
              <p className="mt-3 max-w-xs text-[12.5px] leading-relaxed text-ink-soft">
                A multi-agent research engine for people who have to defend the answer later.
              </p>
            </div>
            <div className="sm:col-span-3">
              <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted">Index</p>
              <ul className="mt-2.5 space-y-1.5">
                {NAV.map((item) => (
                  <li key={item.href}>
                    <a href={item.href} className="text-[13px] text-ink-soft hover:text-accent">
                      {item.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
            <div className="sm:col-span-4">
              <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted">Colophon</p>
              <p className="mt-2.5 text-[12.5px] leading-relaxed text-ink-soft">
                Set in Newsreader and Instrument Sans. Built with FastAPI, LangGraph and Next.js.
                Sources are quoted, never invented.
              </p>
              <a
                href="http://localhost:8000/docs"
                className="mt-2 inline-block font-mono text-[9px] uppercase tracking-[0.14em] text-muted hover:text-accent"
              >
                API reference →
              </a>
            </div>
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 font-mono text-[9px] uppercase tracking-[0.14em] text-muted">
            <span>ResearchFlow · 2026</span>
            <span>Every citation traceable to a retrieved source</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
