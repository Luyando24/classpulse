import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const AXIS_TICK = { fontSize: 10, fill: "#64748B" };
const TOOLTIP_STYLE = { borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 };

export function TrendChart({ series, passMark = 50 }) {
  const data = (series || []).map((point, i) => ({
    name: point.title || `#${i + 1}`,
    pct: point.pct,
  }));
  if (!data.length) return null;
  return (
    <div className="h-48 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 14, bottom: 0, left: -16 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
          <XAxis dataKey="name" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: "#E2E8F0" }} interval="preserveStartEnd" />
          <YAxis domain={[0, 100]} tick={AXIS_TICK} tickLine={false} axisLine={false} />
          <Tooltip formatter={(value) => [`${value}%`, "Score"]} contentStyle={TOOLTIP_STYLE} />
          {passMark != null && <ReferenceLine y={passMark} stroke="#94A3B8" strokeDasharray="4 4" />}
          <Line
            type="monotone"
            dataKey="pct"
            stroke="#0F172A"
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: "#FFCC00", stroke: "#0F172A", strokeWidth: 1.5 }}
            activeDot={{ r: 5, fill: "#FFCC00", stroke: "#0F172A" }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DistributionChart({ distribution }) {
  const data = distribution || [];
  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 16, right: 8, bottom: 0, left: -22 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
          <XAxis dataKey="band" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: "#E2E8F0" }} />
          <YAxis allowDecimals={false} tick={AXIS_TICK} tickLine={false} axisLine={false} />
          <Tooltip formatter={(value) => [value, "Students"]} contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(15,23,42,0.04)" }} />
          <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={44}>
            <LabelList dataKey="count" position="top" style={{ fontSize: 11, fill: "#475569", fontWeight: 700 }} />
            {data.map((row) => (
              <Cell key={row.band} fill={row.count > 0 ? "#0F172A" : "#CBD5E1"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SubjectComparisonChart({ rows }) {
  const data = (rows || []).map((row) => ({
    subject: row.subject,
    Average: row.average,
    "Pass rate": row.pass_rate == null ? null : Math.round(row.pass_rate * 1000) / 10,
  }));
  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
          <XAxis dataKey="subject" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: "#E2E8F0" }} />
          <YAxis domain={[0, 100]} tick={AXIS_TICK} tickLine={false} axisLine={false} />
          <Tooltip formatter={(value, name) => [`${value}%`, name]} contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(15,23,42,0.04)" }} />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Bar dataKey="Average" fill="#0F172A" radius={[4, 4, 0, 0]} maxBarSize={36} />
          <Bar dataKey="Pass rate" fill="#FACC15" radius={[4, 4, 0, 0]} maxBarSize={36} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
