import { useEffect, useState } from "react";
import { api } from "../../../lib/api";
import { errorList, errorText, shortDateTime } from "../../../lib/format";
import { Drawer, EmptyState, ErrorBanner, Loading, RiskBadge, TrendTag, inputClass, labelClass } from "../ui";
import { TrendChart } from "../Charts";

export default function StudentDrawer({ open, classId, studentId, term, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [noteError, setNoteError] = useState("");

  useEffect(() => {
    if (!open || !studentId) return;
    let active = true;
    setData(null);
    setError("");
    setNoteError("");
    setNote("");
    setLoading(true);
    api(`/teacher/classes/${classId}/students/${studentId}?term=${term}`)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(errorText(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, classId, studentId, term]);

  async function addNote(event) {
    event.preventDefault();
    if (!note.trim() || saving) return;
    setSaving(true);
    setNoteError("");
    try {
      const created = await api(`/teacher/classes/${classId}/students/${studentId}/interventions`, {
        method: "POST",
        body: { note: note.trim() },
      });
      setData((current) => ({ ...current, interventions: [created, ...current.interventions] }));
      setNote("");
    } catch (err) {
      setNoteError(errorText(err));
    } finally {
      setSaving(false);
    }
  }

  const summary = data?.summary;
  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={summary ? `${summary.student.name} · ${summary.student.student_number}` : "Student"}
    >
      {loading && <Loading />}
      {error && <ErrorBanner message={error} />}
      {data && (
        <div className="space-y-4">
          <section className="card">
            <div className="card-header">
              <h3 className="text-sm font-black text-slate-950">Support signals</h3>
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{summary.student.class_name}</span>
            </div>
            <div className="card-body space-y-3">
              {data.risk.length === 0 && <EmptyState>No support flags recorded for this student.</EmptyState>}
              {data.risk.map((entry, i) => (
                <div key={`${entry.subject_id}-${i}`} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-slate-900">{entry.subject}</span>
                    <RiskBadge label={entry.label} />
                    <span className="ml-auto font-mono text-xs text-slate-500">
                      {Math.round(entry.probability * 100)}%
                    </span>
                  </div>
                  {entry.reasons?.length > 0 && (
                    <ul className="mt-2 space-y-1 text-xs leading-relaxed text-slate-600">
                      {entry.reasons.map((reason, j) => (
                        <li key={j} className="flex gap-1.5">
                          <span className="text-slate-400">·</span>
                          {reason}
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-slate-400">
                    {entry.model_version} · {shortDateTime(entry.created_at)}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {summary.subjects.length === 0 && (
            <div className="card">
              <div className="card-body">
                <EmptyState>No grades recorded for this term yet.</EmptyState>
              </div>
            </div>
          )}
          {summary.subjects.map((subject) => (
            <section key={subject.subject_id} className="card">
              <div className="card-header">
                <div>
                  <h3 className="text-sm font-black text-slate-950">{subject.subject}</h3>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Average {subject.average ?? "—"}% · latest {subject.latest}% · {subject.assessments} assessments
                  </p>
                </div>
                <TrendTag trend={subject.trend} />
              </div>
              <div className="card-body">
                <TrendChart series={subject.series} passMark={subject.pass_mark} />
                {subject.goal && (
                  <p className="mt-2 text-xs text-slate-500">
                    Goal {subject.goal.target_percent}% ·{" "}
                    {subject.goal.on_track ? "on track" : `${subject.goal.gap} points away`}
                  </p>
                )}
              </div>
            </section>
          ))}

          <section className="card">
            <div className="card-header">
              <h3 className="text-sm font-black text-slate-950">Intervention notes</h3>
            </div>
            <div className="card-body space-y-4">
              <form onSubmit={addNote} className="space-y-2">
                <label htmlFor="intervention-note" className={labelClass}>
                  Add a note
                </label>
                <textarea
                  id="intervention-note"
                  rows={2}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className={inputClass}
                  placeholder="What action was taken?"
                />
                {noteError && <ErrorBanner message={noteError} />}
                <div className="flex justify-end">
                  <button type="submit" disabled={saving || !note.trim()} className="btn-primary text-xs font-bold">
                    {saving ? "Saving…" : "Add note"}
                  </button>
                </div>
              </form>
              {data.interventions.length === 0 ? (
                <EmptyState>No intervention notes yet.</EmptyState>
              ) : (
                <ul className="space-y-2.5">
                  {data.interventions.map((item) => (
                    <li key={item.id} className="rounded-lg border border-slate-200 px-3 py-2.5">
                      <p className="text-sm text-slate-800">{item.note}</p>
                      <p className="mt-1 font-mono text-[10px] uppercase tracking-wider text-slate-400">
                        {item.teacher_name} · {shortDateTime(item.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>
        </div>
      )}
    </Drawer>
  );
}
