"use client";

import { AnimatePresence, motion } from "framer-motion";
import { LogOut, Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { useAuth } from "@/components/providers/auth-provider";
import { Logo } from "@/components/logo";
import { Badge } from "@/components/ui";
import { api } from "@/lib/api";
import type { ProviderStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "Dashboard", no: "01" },
  { href: "/research/new", label: "New session", no: "02" },
  { href: "/history", label: "Archive", no: "03" },
  { href: "/settings", label: "Settings", no: "04" },
];

export function useProviders(): ProviderStatus | null {
  const [providers, setProviders] = useState<ProviderStatus | null>(null);
  useEffect(() => {
    let cancelled = false;
    api
      .meta()
      .then((meta) => {
        if (!cancelled) setProviders(meta.providers);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);
  return providers;
}

function SidebarContents({
  pathname,
  providers,
  onNavigate,
}: {
  pathname: string;
  providers: ProviderStatus | null;
  onNavigate?: () => void;
}) {
  const { user, logout } = useAuth();
  const initials = (user?.full_name || user?.email || "?")
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

  return (
    <>
      <div className="flex items-baseline justify-between px-4 pt-5">
        <Logo href="/dashboard" />
        {onNavigate && (
          <button onClick={onNavigate} aria-label="Close navigation" className="text-muted">
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <p className="mt-7 px-4 font-mono text-[9px] uppercase tracking-[0.2em] text-muted">
        Workspace
      </p>

      <nav className="mt-2 flex flex-col border-t border-line">
        {NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "flex items-baseline gap-3 border-b border-line px-4 py-2.5 transition-colors",
                active
                  ? "border-l-2 border-l-accent bg-paper-card pl-[14px] text-ink"
                  : "border-l-2 border-l-transparent text-muted hover:text-ink",
              )}
            >
              <span className="font-mono text-[9px] tabular-nums text-muted">{item.no}</span>
              <span className="text-[13px]">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="mt-6 px-4">
        <p className="font-mono text-[9px] uppercase tracking-[0.2em] text-muted">Sources</p>
        <dl className="mt-2 border-t border-line text-[11.5px]">
          <div className="flex items-baseline justify-between border-b border-line py-1.5">
            <dt className="text-muted">Language model</dt>
            <dd
              className={cn(
                "font-mono text-[10px] uppercase tracking-[0.08em]",
                providers?.llm_configured ? "text-positive" : "text-caution",
              )}
            >
              {providers?.llm_provider ?? "…"}
            </dd>
          </div>
          <div className="flex items-baseline justify-between border-b border-line py-1.5">
            <dt className="text-muted">Web search</dt>
            <dd
              className={cn(
                "font-mono text-[10px] uppercase tracking-[0.08em]",
                providers?.search_configured ? "text-positive" : "text-caution",
              )}
            >
              {providers?.search_provider ?? "…"}
            </dd>
          </div>
        </dl>
        {providers?.demo_mode && (
          <Link
            href="/settings"
            className="mt-2 inline-block border-b border-line pb-0.5 font-mono text-[9px] uppercase tracking-[0.12em] text-caution hover:border-caution"
          >
            Sample providers active
          </Link>
        )}
      </div>

      <div className="mt-auto border-t border-line px-4 py-3">
        <div className="flex items-center gap-2.5">
          <span className="grid h-7 w-7 shrink-0 place-items-center border border-line font-mono text-[10px] text-ink">
            {initials || "RF"}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[12px] text-ink">{user?.full_name || "Researcher"}</p>
            <p className="truncate font-mono text-[9px] text-muted">{user?.email}</p>
          </div>
          <button
            onClick={logout}
            className="text-muted transition-colors hover:text-danger"
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </>
  );
}

export function AppShell({
  children,
  title,
  subtitle,
  actions,
  wide = false,
}: {
  children: ReactNode;
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
  wide?: boolean;
}) {
  const pathname = usePathname();
  const providers = useProviders();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  return (
    <div className="min-h-screen bg-paper lg:flex">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[232px] flex-col border-r border-ink bg-paper-raised lg:flex">
        <SidebarContents pathname={pathname} providers={providers} />
      </aside>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            className="fixed inset-0 z-40 lg:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <div className="absolute inset-0 bg-ink/50" onClick={() => setMobileOpen(false)} />
            <motion.aside
              className="absolute inset-y-0 left-0 flex w-[262px] flex-col border-r border-ink bg-paper-raised"
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: "tween", duration: 0.22 }}
            >
              <SidebarContents
                pathname={pathname}
                providers={providers}
                onNavigate={() => setMobileOpen(false)}
              />
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col lg:pl-[232px]">
        <header className="sticky top-0 z-20 border-b border-ink bg-paper/95">
          <div
            className={cn(
              "mx-auto flex flex-wrap items-end gap-4 px-5 py-4 sm:px-7",
              wide ? "max-w-[1440px]" : "max-w-[1180px]",
            )}
          >
            <button
              className="-ml-2 mr-1 p-2 text-ink lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0 flex-1">
              <h1 className="truncate text-[1.55rem] leading-tight text-ink sm:text-[1.7rem]">
                {title}
              </h1>
              {subtitle && (
                <div className="mt-1 truncate font-mono text-[9.5px] uppercase tracking-[0.13em] text-muted">
                  {subtitle}
                </div>
              )}
            </div>
            {providers?.demo_mode && (
              <Badge tone="warning" className="hidden sm:inline-flex">
                Sample
              </Badge>
            )}
            {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
          </div>
        </header>

        <main
          className={cn(
            "mx-auto w-full flex-1 px-5 py-6 sm:px-7 sm:py-8",
            wide ? "max-w-[1440px]" : "max-w-[1180px]",
          )}
        >
          {children}
        </main>

        <footer className="border-t border-line px-5 py-4 sm:px-7">
          <div
            className={cn(
              "mx-auto flex flex-wrap items-baseline justify-between gap-2 font-mono text-[9px] uppercase tracking-[0.13em] text-muted",
              wide ? "max-w-[1440px]" : "max-w-[1180px]",
            )}
          >
            <span>ResearchFlow · every citation traceable to a retrieved source</span>
            <span>Working papers, not summaries</span>
          </div>
        </footer>
      </div>
    </div>
  );
}
