import { useId } from "react";

export function Sparkline({ values, width = 320, height = 88, className = "" }) {
  const uid = useId().replace(/:/g, "");
  const pad = 5;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;

  const pts = values.map((v, i) => [
    pad + (i * (width - pad * 2)) / (values.length - 1),
    height - pad - ((v - min) / span) * (height - pad * 2),
  ]);

  let line = `M ${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length; i += 1) {
    const [px, py] = pts[i - 1];
    const [cx, cy] = pts[i];
    const mx = (px + cx) / 2;
    line += ` C ${mx} ${py}, ${mx} ${cy}, ${cx} ${cy}`;
  }
  const area = `${line} L ${pts[pts.length - 1][0]} ${height} L ${pts[0][0]} ${height} Z`;
  const last = pts[pts.length - 1];

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className={className} preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient id={`grad-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFCC00" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#FFCC00" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0.25, 0.5, 0.75].map((f) => (
        <line
          key={f}
          x1="0"
          x2={width}
          y1={height * f}
          y2={height * f}
          stroke="rgba(148,163,184,0.12)"
          strokeDasharray="3 5"
        />
      ))}
      <path d={area} fill={`url(#grad-${uid})`} />
      <path d={line} fill="none" stroke="#FFCC00" strokeWidth="2.4" strokeLinecap="round" />
      <circle cx={last[0]} cy={last[1]} r="3.6" fill="#FFCC00" />
      <circle cx={last[0]} cy={last[1]} r="7" fill="#FFCC00" opacity="0.22" />
    </svg>
  );
}

export function GradeBars({ data, className = "" }) {
  const max = Math.max(...data.map((d) => d.v));
  const tone = {
    a: "bg-emerald-400/80",
    b: "bg-emerald-400/55",
    c: "bg-[#FFCC00]/80",
    d: "bg-amber-500/70",
    f: "bg-red-500/70",
  };
  return (
    <div className={`flex items-end gap-2 ${className}`}>
      {data.map((d) => (
        <div key={d.g} className="flex flex-1 flex-col items-center gap-1.5">
          <div className="flex h-10 w-full items-end overflow-hidden rounded-[2px] bg-white/[0.04]">
            <div className={`w-full rounded-[1px] ${tone[d.tone]}`} style={{ height: `${(d.v / max) * 100}%` }} />
          </div>
          <span className="font-mono text-[9px] text-slate-500">{d.g}</span>
        </div>
      ))}
    </div>
  );
}

export function MiniGoalBar({ value = 68.4, target = 70 }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
      <div
        className="h-full rounded-full bg-[#FFCC00]"
        style={{ width: `${Math.min(100, (value / target) * 100)}%` }}
      />
    </div>
  );
}
