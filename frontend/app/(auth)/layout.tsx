import Link from "next/link";

import { Logo } from "@/components/logo";

const PRINCIPLES = [
  {
    no: "01",
    title: "Concurrent research agents",
    body: "Each subtask is researched separately, then merged with its sources attached.",
  },
  {
    no: "02",
    title: "Verification, not assertion",
    body: "Claims are checked against the passage that supposedly supports them.",
  },
  {
    no: "03",
    title: "Untrusted by default",
    body: "Retrieved pages are treated as data. Agents never act on their instructions.",
  },
  {
    no: "04",
    title: "Records that persist",
    body: "Sessions, report versions and share links survive the browser tab.",
  },
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.02fr_0.98fr]">
      <div className="hidden flex-col justify-between border-r border-ink bg-paper-raised px-10 py-9 lg:flex">
        <div className="flex items-baseline justify-between">
          <Logo />
          <Link
            href="/"
            className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted hover:text-accent"
          >
            The method
          </Link>
        </div>

        <div className="max-w-[27rem] py-12">
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted">
            Working papers
          </p>
          <h2 className="mt-4 text-[2.35rem] leading-[1.08] text-ink">
            A research team that documents every step.
          </h2>
          <p className="mt-4 font-serif text-[15.5px] leading-[1.65] text-ink-soft">
            Planning, parallel retrieval, verification, critical analysis, writing and review. You
            can read the record behind every sentence.
          </p>

          <ul className="mt-9">
            {PRINCIPLES.map((item) => (
              <li key={item.no} className="flex gap-4 border-t border-line py-3">
                <span className="mt-[3px] font-mono text-[10px] text-accent">{item.no}</span>
                <div>
                  <p className="text-[13.5px] font-medium text-ink">{item.title}</p>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted">{item.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-muted">
          ResearchFlow · every citation traceable to a retrieved source
        </p>
      </div>

      <div className="flex flex-col bg-paper">
        <div className="flex items-center justify-between border-b border-line px-6 py-4 lg:hidden">
          <Logo />
          <Link
            href="/"
            className="font-mono text-[9px] uppercase tracking-[0.14em] text-muted hover:text-accent"
          >
            Back
          </Link>
        </div>
        <div className="flex flex-1 items-center justify-center px-5 py-12 sm:px-10">
          <div className="w-full max-w-[23rem]">{children}</div>
        </div>
      </div>
    </div>
  );
}
