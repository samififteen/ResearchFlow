import Link from "next/link";

import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "grid h-[22px] w-[18px] items-end justify-between gap-[2px] border-b border-ink pb-[2px]",
        className,
      )}
      aria-hidden="true"
    >
      <span className="w-full bg-ink" style={{ height: "38%" }} />
      <span className="w-full bg-ink" style={{ height: "62%" }} />
      <span className="w-full bg-accent" style={{ height: "100%" }} />
      <span className="w-full bg-ink" style={{ height: "52%" }} />
    </span>
  );
}

export function Logo({
  href = "/",
  compact = false,
  tone = "ink",
}: {
  href?: string;
  compact?: boolean;
  tone?: "ink" | "paper";
}) {
  return (
    <Link
      href={href}
      className={cn(
        "group inline-flex items-baseline gap-2.5",
        tone === "paper" ? "text-paper" : "text-ink",
      )}
      aria-label="ResearchFlow home"
    >
      {!compact && (
        <span className="masthead text-[22px] leading-none tracking-[-0.02em]">
          ResearchFlow
        </span>
      )}
      {compact && <LogoMark className={tone === "paper" ? "border-paper" : ""} />}
    </Link>
  );
}
