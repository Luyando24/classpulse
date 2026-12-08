import { GradeBars, Sparkline } from "./Charts";

const GRADES = [
  { g: "A", v: 5, tone: "a" },
  { g: "B", v: 9, tone: "b" },
  { g: "C", v: 12, tone: "c" },
  { g: "D", v: 4, tone: "d" },
  { g: "F", v: 2, tone: "f" },
];

const ATTENTION = [
  {
    initials: "MB",
    name: "M. Banda",
    subject: "Mathematics · Algebra",
    delta: "−12",
    chip: "text-amber-300",
    lamp: "bg-amber-400",
  },
  {
    initials: "TK",
    name: "T. Kapata",
    subject: "Physics · Written",
    delta: "−9",
    chip: "text-red-300",
    lamp: "bg-red-500",
  },
];

export default function ClassPanel() {
  return (
    <div className="relative w-full max-w-[430px]">
      <div className="pointer-events-none absolute -inset-10 rounded-[40px] bg-[#FFCC00]/[0.07] blur-3xl" aria-hidden="true" />

      <div className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#0B0F1A] shadow-2xl shadow-black/60">
        <div className="flex items-center justify-between border-b border-white/5 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <span className="relative flex h-2 w-2">
              <span className="pulse-ring absolute inline-flex h-full w-full rounded-[1px] bg-emerald-500" />
              <span className="relative inline-flex h-2 w-2 rounded-[1px] bg-emerald-500" />
            </span>
            <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-slate-300">Form 4B · Biology</span>
          </div>
          <span className="rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wider text-slate-400">
            Term 2
          </span>
        </div>

        <div className="px-5 pb-4 pt-5">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Class average</p>
              <div className="mt-1 flex items-end gap-2">
                <span className="text-4xl font-black leading-none tracking-tight text-white tabular-nums">
                  68.4<span className="text-xl">%</span>
                </span>
                <span className="mb-1 inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                  <svg className="h-2.5 w-2.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M7 17L17 7M17 7h-7M17 7v7" />
                  </svg>
                  4.2 pts
                </span>
              </div>
            </div>
            <div className="text-right">
              <p className="font-mono text-[9px] uppercase tracking-wider text-slate-500">On track</p>
              <p className="text-sm font-bold text-slate-200 tabular-nums">
                24<span className="text-slate-500">/32</span>
              </p>
            </div>
          </div>

          <Sparkline values={[61, 63.5, 62.8, 65.4, 64.9, 67.1, 68.4]} className="mt-4 h-[72px] w-full" />

          <div className="mt-3 flex items-center justify-between">
            <span className="font-mono text-[9px] uppercase tracking-wider text-slate-500">Grade distribution</span>
            <span className="font-mono text-[9px] text-slate-500">n = 32</span>
          </div>
          <GradeBars data={GRADES} className="mt-2" />
        </div>

        <div className="border-t border-white/5 px-5 py-3">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
              <span className="status-lamp bg-amber-400" />
              Needs attention · 3 of 32
            </span>
            <span className="text-[10px] font-semibold text-[#FFCC00]">Explain all</span>
          </div>
          <div className="mt-2 space-y-1.5">
            {ATTENTION.map((student) => (
              <div
                key={student.initials}
                className="flex items-center gap-2.5 rounded-lg border border-white/5 bg-white/[0.03] px-2.5 py-2"
              >
                <span className="grid h-6 w-6 place-items-center rounded-md border border-white/10 bg-white/[0.05] font-mono text-[9px] text-slate-300">
                  {student.initials}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[11px] font-semibold text-slate-200">{student.name}</p>
                  <p className="truncate font-mono text-[9px] text-slate-500">{student.subject}</p>
                </div>
                <span className={`font-mono text-[11px] font-medium ${student.chip}`}>{student.delta}</span>
                <span className={`status-lamp ${student.lamp}`} />
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between border-t border-white/5 bg-white/[0.02] px-5 py-2.5">
          <span className="font-mono text-[9px] uppercase tracking-wider text-slate-500">Risk model · ROC-AUC 0.88</span>
          <span className="flex items-center gap-1.5 font-mono text-[9px] text-slate-500">
            <span className="h-1 w-1 rounded-full bg-emerald-400" />
            Updated 2 min ago
          </span>
        </div>
      </div>

      <div className="absolute -right-3 -top-4 hidden items-center gap-2 rounded-full border border-white/10 bg-slate-950/90 px-3 py-1.5 shadow-xl backdrop-blur sm:flex">
        <span className="status-lamp bg-amber-400" />
        <span className="font-mono text-[9px] uppercase tracking-wider text-slate-300">Explainable flag</span>
      </div>
    </div>
  );
}
