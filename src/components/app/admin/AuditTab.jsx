import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../../../lib/api";
import { errorText, shortDateTime } from "../../../lib/format";
import { EmptyState, ErrorBanner, Loading, inputClass } from "../ui";

function detailsText(details) {
  if (!details || Object.keys(details).length === 0) return "—";
  try {
    return JSON.stringify(details);
  } catch {
    return String(details);
  }
}

export default function AuditTab() {
  const [rows, setRows] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api("/admin/audit?limit=200");
      setRows(data);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const visible = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const list = rows || [];
    if (!q) return list;
    return list.filter(
      (r) =>
        r.action.toLowerCase().includes(q) ||
        r.entity.toLowerCase().includes(q) ||
        (r.actor_name || "").toLowerCase().includes(q)
    );
  }, [rows, filter]);

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="text-sm font-black text-slate-950">Audit log</h2>
          <p className="mt-0.5 text-[11px] text-slate-500">Most recent {rows ? rows.length : 0} actions</p>
        </div>
        <button type="button" onClick={load} disabled={loading} className="btn-secondary px-3 py-1.5 text-xs font-bold">
          {loading ? "Loading…" : "Reload"}
        </button>
      </div>

      <div className="border-b border-slate-100 px-5 py-3">
        <input
          aria-label="Filter audit log"
          className={`${inputClass} w-full max-w-xs py-1.5`}
          placeholder="Filter by action, entity or actor"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
      </div>

      {error && (
        <div className="p-5">
          <ErrorBanner message={error} />
        </div>
      )}
      {loading && !rows && <Loading />}
      {rows && visible.length === 0 && (
        <div className="card-body">
          <EmptyState>No audit entries match this filter.</EmptyState>
        </div>
      )}
      {rows && visible.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-2.5">Time</th>
                <th className="px-3 py-2.5">Actor</th>
                <th className="px-3 py-2.5">Action</th>
                <th className="px-3 py-2.5">Entity</th>
                <th className="px-5 py-2.5">Details</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((r) => (
                <tr key={r.id} className="border-b border-slate-50 align-top last:border-0">
                  <td className="whitespace-nowrap px-5 py-2.5 font-mono text-xs text-slate-500">
                    {shortDateTime(r.created_at)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 font-semibold text-slate-800">
                    {r.actor_name || "System"}
                  </td>
                  <td className="px-3 py-2.5">
                    <span className="inline-flex rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                      {r.action}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-slate-600">
                    {r.entity}
                    {r.entity_id !== null && r.entity_id !== undefined && (
                      <span className="ml-1 font-mono text-xs text-slate-400">#{r.entity_id}</span>
                    )}
                  </td>
                  <td className="max-w-[280px] truncate px-5 py-2.5 font-mono text-[11px] text-slate-500">
                    <span title={detailsText(r.details)}>{detailsText(r.details)}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
