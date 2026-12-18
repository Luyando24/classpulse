import { useState } from "react";
import { api } from "../../../lib/api";
import { errorList, shortDate } from "../../../lib/format";
import { EmptyState, ErrorBanner, Modal, Spinner, inputClass, labelClass, selectClass, selectStyle } from "../ui";

const KINDS = ["test", "quiz", "assignment", "exam"];

function todayIso() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export default function GradeEntry({ classId, term, subjectId, subjects, assessments, onChanged, onGradesSaved }) {
  const [sheet, setSheet] = useState(null);
  const [draft, setDraft] = useState({});
  const [sheetLoading, setSheetLoading] = useState(false);
  const [sheetError, setSheetError] = useState("");
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createErrors, setCreateErrors] = useState([]);
  const [form, setForm] = useState({ subject_id: "", title: "", kind: "test", max_score: 100, weight: 10, held_on: todayIso(), term: 1 });

  async function loadSheet(assessmentId) {
    setSheetLoading(true);
    setSheetError("");
    setMessage("");
    setErrors([]);
    try {
      const data = await api(`/teacher/assessments/${assessmentId}/grades`);
      setSheet(data);
      const next = {};
      for (const row of data.grades) {
        next[row.student_number] = row.score === null || row.score === undefined ? "" : String(row.score);
      }
      setDraft(next);
    } catch (err) {
      setSheetError(err.message || "Could not load the grade sheet");
    } finally {
      setSheetLoading(false);
    }
  }

  function openSheet(assessmentId) {
    loadSheet(assessmentId);
  }

  function closeSheet() {
    setSheet(null);
    setDraft({});
    setSheetError("");
    setMessage("");
    setErrors([]);
  }

  function openCreate() {
    setCreateErrors([]);
    setForm({
      subject_id: subjectId !== "" ? String(subjectId) : String(subjects[0]?.id ?? ""),
      title: "",
      kind: "test",
      max_score: 100,
      weight: 10,
      held_on: todayIso(),
      term: term || 1,
    });
    setCreateOpen(true);
  }

  async function submitCreate(event) {
    event.preventDefault();
    if (creating) return;
    setCreating(true);
    setCreateErrors([]);
    try {
      const created = await api(`/teacher/classes/${classId}/assessments`, {
        method: "POST",
        body: {
          subject_id: Number(form.subject_id),
          title: form.title,
          kind: form.kind,
          max_score: Number(form.max_score),
          weight: Number(form.weight),
          held_on: form.held_on,
          term: Number(form.term),
        },
      });
      setCreateOpen(false);
      await onChanged(created);
      await loadSheet(created.id);
    } catch (err) {
      setCreateErrors(errorList(err));
    } finally {
      setCreating(false);
    }
  }

  function changedEntries() {
    if (!sheet) return [];
    const entries = [];
    for (const row of sheet.grades) {
      const original = row.score === null || row.score === undefined ? "" : String(row.score);
      const value = (draft[row.student_number] ?? "").trim();
      if (value !== "" && value !== original) {
        entries.push({ student_number: row.student_number, score: value });
      }
    }
    return entries;
  }

  async function saveScores() {
    const entries = changedEntries();
    if (!entries.length || saving || !sheet) return;
    setSaving(true);
    setErrors([]);
    setMessage("");
    try {
      const res = await api(`/teacher/assessments/${sheet.assessment.id}/grades`, {
        method: "PUT",
        body: { entries },
      });
      await loadSheet(sheet.assessment.id);
      setMessage(`Saved ${res.saved} score${res.saved === 1 ? "" : "s"} · ${res.predictions_updated} predictions refreshed`);
      onGradesSaved?.();
    } catch (err) {
      setErrors(errorList(err));
    } finally {
      setSaving(false);
    }
  }

  async function uploadFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || uploading || !sheet) return;
    setUploading(true);
    setErrors([]);
    setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await api(`/teacher/assessments/${sheet.assessment.id}/grades`, { method: "POST", body });
      await loadSheet(sheet.assessment.id);
      setMessage(`Imported ${res.saved} score${res.saved === 1 ? "" : "s"} · ${res.predictions_updated} predictions refreshed`);
      onGradesSaved?.();
    } catch (err) {
      setErrors(errorList(err));
    } finally {
      setUploading(false);
    }
  }

  const dirty = changedEntries().length > 0;
  const maxScore = sheet?.assessment.max_score ?? 100;

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="text-sm font-black text-slate-950">Grades</h2>
          <p className="mt-0.5 text-[11px] text-slate-500">
            Term {term}
            {subjectId !== "" ? ` · ${subjects.find((s) => s.id === subjectId)?.name || ""}` : " · all subjects"}
          </p>
        </div>
        <button type="button" onClick={openCreate} className="btn-primary px-3 py-1.5 text-xs font-bold">
          New assessment
        </button>
      </div>
      {assessments.length === 0 ? (
        <div className="card-body">
          <EmptyState>No assessments for this selection yet.</EmptyState>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-2.5">Assessment</th>
                <th className="px-3 py-2.5">Subject</th>
                <th className="px-3 py-2.5">Date</th>
                <th className="px-3 py-2.5 text-right">Weight</th>
                <th className="px-3 py-2.5 text-right">Max</th>
                <th className="px-3 py-2.5 text-right">Graded</th>
                <th className="px-5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {assessments.map((a) => (
                <tr key={a.id} className="border-b border-slate-50 last:border-0">
                  <td className="px-5 py-2.5">
                    <span className="font-bold text-slate-900">{a.title}</span>
                    <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                      {a.kind}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-slate-700">{a.subject}</td>
                  <td className="px-3 py-2.5 text-slate-600">{shortDate(a.held_on)}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600">{a.weight}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600">{a.max_score}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600">{a.graded}</td>
                  <td className="px-5 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => openSheet(a.id)}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
                    >
                      Enter grades
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        open={createOpen}
        title="New assessment"
        onClose={() => setCreateOpen(false)}
        width="max-w-lg"
      >
        <form onSubmit={submitCreate} className="space-y-4">
          {createErrors.length > 0 && <ErrorBanner errors={createErrors} />}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="a-subject" className={labelClass}>
                Subject
              </label>
              <select
                id="a-subject"
                className={selectClass}
                style={selectStyle}
                value={form.subject_id}
                onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="a-kind" className={labelClass}>
                Type
              </label>
              <select
                id="a-kind"
                className={selectClass}
                style={selectStyle}
                value={form.kind}
                onChange={(e) => setForm({ ...form, kind: e.target.value })}
              >
                {KINDS.map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="a-title" className={labelClass}>
              Title
            </label>
            <input
              id="a-title"
              className={inputClass}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g. Algebra test"
              required
            />
          </div>
          <div className="grid grid-cols-4 gap-3">
            <div>
              <label htmlFor="a-date" className={labelClass}>
                Held on
              </label>
              <input
                id="a-date"
                type="date"
                className={inputClass}
                value={form.held_on}
                onChange={(e) => setForm({ ...form, held_on: e.target.value })}
                required
              />
            </div>
            <div>
              <label htmlFor="a-weight" className={labelClass}>
                Weight
              </label>
              <input
                id="a-weight"
                type="number"
                min="0.1"
                step="any"
                className={inputClass}
                value={form.weight}
                onChange={(e) => setForm({ ...form, weight: e.target.value })}
                required
              />
            </div>
            <div>
              <label htmlFor="a-max" className={labelClass}>
                Max score
              </label>
              <input
                id="a-max"
                type="number"
                min="1"
                step="any"
                className={inputClass}
                value={form.max_score}
                onChange={(e) => setForm({ ...form, max_score: e.target.value })}
                required
              />
            </div>
            <div>
              <label htmlFor="a-term" className={labelClass}>
                Term
              </label>
              <input
                id="a-term"
                type="number"
                min="1"
                step="1"
                className={inputClass}
                value={form.term}
                onChange={(e) => setForm({ ...form, term: e.target.value })}
                required
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary text-xs font-bold">
              Cancel
            </button>
            <button type="submit" disabled={creating} className="btn-primary text-xs font-bold">
              {creating ? "Creating…" : "Create assessment"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={sheet !== null}
        title={sheet ? `${sheet.assessment.title} · ${sheet.assessment.subject}` : "Grades"}
        onClose={closeSheet}
        width="max-w-3xl"
      >
        {sheetLoading && !sheet && (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
            <Spinner /> Loading sheet…
          </div>
        )}
        {sheetError && <ErrorBanner message={sheetError} />}
        {sheet && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
              <span>{shortDate(sheet.assessment.held_on)}</span>
              <span>Max {sheet.assessment.max_score}</span>
              <span>Weight {sheet.assessment.weight}</span>
              <span>{sheet.assessment.kind}</span>
              <span className="ml-auto">
                <label className={`btn-secondary cursor-pointer px-3 py-1.5 text-xs font-bold ${uploading ? "opacity-60" : ""}`}>
                  {uploading ? "Importing…" : "Upload CSV or Excel"}
                  <input type="file" accept=".csv,.xlsx,.xlsm" className="hidden" onChange={uploadFile} disabled={uploading} />
                </label>
              </span>
            </div>

            {message && (
              <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700">
                {message}
              </p>
            )}
            {errors.length > 0 && <ErrorBanner errors={errors} />}

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                    <th className="px-4 py-2">Student</th>
                    <th className="px-3 py-2">Number</th>
                    <th className="px-4 py-2 text-right">Score (0–{maxScore})</th>
                  </tr>
                </thead>
                <tbody>
                  {sheet.grades.map((row) => (
                    <tr key={row.student_number} className="border-b border-slate-50 last:border-0">
                      <td className="px-4 py-2 font-semibold text-slate-900">{row.name}</td>
                      <td className="px-3 py-2 font-mono text-xs text-slate-500">{row.student_number}</td>
                      <td className="px-4 py-2 text-right">
                        <input
                          type="number"
                          min="0"
                          max={maxScore}
                          step="any"
                          aria-label={`Score for ${row.name}`}
                          value={draft[row.student_number] ?? ""}
                          onChange={(e) => setDraft({ ...draft, [row.student_number]: e.target.value })}
                          className={`${inputClass} w-24 px-2 py-1 text-right font-mono`}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-end gap-2">
              <button type="button" onClick={closeSheet} className="btn-secondary text-xs font-bold">
                Close
              </button>
              <button type="button" onClick={saveScores} disabled={!dirty || saving} className="btn-primary text-xs font-bold">
                {saving ? "Saving…" : dirty ? `Save ${changedEntries().length} change${changedEntries().length === 1 ? "" : "s"}` : "No changes"}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </section>
  );
}
