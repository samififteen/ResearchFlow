"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const INK = "#1A1815";
const SIGNAL = "#8C2A1A";
const MUTED = "#6B6459";

const AXIS = { fontSize: 10, fill: MUTED, fontFamily: "var(--font-mono)" };

function TooltipShell({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: { name?: string; value?: number | string; color?: string }[];
  label?: string | number;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="border border-ink bg-paper px-3 py-2 text-xs">
      <p className="mb-1 font-mono text-[9px] uppercase tracking-[0.14em] text-muted">{label}</p>
      {payload.map((entry, index) => (
        <p key={index} className="flex items-center gap-2 text-ink">
          <span className="h-1.5 w-1.5" style={{ background: entry.color }} />
          <span className="text-muted">{entry.name}</span>
          <span className="font-mono">{entry.value}</span>
        </p>
      ))}
    </div>
  );
}

export function ActivityChart({ data }: { data: { date: string; sessions: number }[] }) {
  const formatted = data.map((item) => ({
    ...item,
    label: new Date(item.date).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
  }));
  return (
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={formatted} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
        <XAxis
          dataKey="label"
          tick={AXIS}
          axisLine={{ stroke: "rgba(26,24,21,0.18)" }}
          tickLine={false}
          interval={2}
        />
        <YAxis tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} width={32} />
        <Tooltip content={<TooltipShell />} cursor={{ stroke: SIGNAL, strokeOpacity: 0.25 }} />
        <Area
          type="linear"
          dataKey="sessions"
          name="Sessions"
          stroke={SIGNAL}
          strokeWidth={1.5}
          fill={SIGNAL}
          fillOpacity={0.07}
          dot={false}
          activeDot={{ r: 3, fill: SIGNAL }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

const VERDICT_COLORS: Record<string, string> = {
  Verified: "#2C5F47",
  "Partially supported": "#7A5A16",
  Unsupported: "#96201D",
  Contradictory: "#6B1F12",
  Unverified: "#8A8378",
};

export function VerdictChart({
  data,
}: {
  data: { verdict: string; count: number }[];
}) {
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 0, left: 0 }}>
        <XAxis type="number" hide />
        <YAxis
          type="category"
          dataKey="verdict"
          tick={AXIS}
          axisLine={false}
          tickLine={false}
          width={118}
        />
        <Tooltip content={<TooltipShell />} cursor={{ fill: "rgba(26,24,21,0.04)" }} />
        <Bar dataKey="count" name="Claims" radius={0} barSize={12}>
          {data.map((entry) => (
            <Cell key={entry.verdict} fill={VERDICT_COLORS[entry.verdict] ?? MUTED} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function DepthChart({ data }: { data: { depth: string; count: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={160}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
        <XAxis
          dataKey="depth"
          tick={AXIS}
          axisLine={{ stroke: "rgba(26,24,21,0.18)" }}
          tickLine={false}
        />
        <YAxis tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} width={28} />
        <Tooltip content={<TooltipShell />} cursor={{ fill: "rgba(26,24,21,0.04)" }} />
        <Bar dataKey="count" name="Sessions" fill={INK} radius={0} barSize={22} />
      </BarChart>
    </ResponsiveContainer>
  );
}
