import { useState } from "react";
import { api } from "../../../lib/api";
import { errorList } from "../../../lib/format";
import { EmptyState, ErrorBanner, inputClass, labelClass, selectClass, selectStyle } from "../ui";

function ClassRow({ klass, subjects, teachers, onChanged }) {
  const [subjectId, setSubjectId] = useState("");
  const [teacherId, setTeacherId] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState([]);

  async function assign(event) {
    event.preventDefault();
    if (busy) return;
    if (!subjectId || !teacherId) {
      setErrors(["Choose a subject and a teacher."]);
      return;
    }
    setBusy(true);
    setErrors([]);
    try {
      await api("/admin/enrolments", {
        method: "POST",
        body: { class_id: klass.id, subject_id: Number(subjectId), teacher_id: Number(teacherId) },
      });
      setSubjectId("");
      setTeacherId("");
      await onChanged();
    } catch (err) {
      setErrors(errorList(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(enrolmentId) {
    if (busy) return;
    setBusy(true);
    setErrors([]);
    try {
      await api(`/admin/enrolments/${enrolmentId}`, { method: "DELETE" });
      await onChanged();
    } catch (err) {
      setErrors(errorList(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-black text-slate-950">{klass.name}</h3>
        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-slate-500">
          {klass.year}
        </span>
        <span className="ml-auto text-xs text-slate-500">
          {klass.student_count} student{klass.student_count === 1 ? "" : "s"}
        </span>
      </div>

      {klass.enrolments.length === 0 ? (
        <p className="mt-3 text-xs text-slate-500">No subjects assigned to this class yet.</p>
      ) : (
        <ul className="mt-3 space-y-1.5">
          {klass.enrolments.map((e) => (
            <li
              key={e.id}
              className="flex flex-wrap items-center gap-2 rounded-md border border-slate-100 bg-slate-50/60 px-3 py-1.5 text-xs"
            >
              <span className="font-bold text-slate-800">{e.subject}</span>
              <span className="text-slate-400">·</span>
              <span className="text-slate-600">{e.teacher_name}</span>
              <button
                type="button"
                onClick={() => remove(e.id)}
                disabled={busy}
                aria-label={`Remove ${e.subject} for ${e.teacher_name}`}
                className="ml-auto rounded border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-bold text-slate-600 transition hover:border-red-300 hover:text-red-700 disabled:opacity-50"
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={assign} className="mt-3 flex flex-wrap items-end gap-2">
        <div className="min-w-[130px] flex-1">
          <label htmlFor={`as-subject-${klass.id}`} className={labelClass}>
            Subject
          </label>
          <select
            id={`as-subject-${klass.id}`}
            className={`${selectClass} py-1.5 text-xs`}
            style={selectStyle}
            value={subjectId}
            onChange={(e) => setSubjectId(e.target.value)}
          >
            <option value="">Choose subject</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
        <div className="min-w-[130px] flex-1">
          <label htmlFor={`as-teacher-${klass.id}`} className={labelClass}>
            Teacher
          </label>
          <select
            id={`as-teacher-${klass.id}`}
            className={`${selectClass} py-1.5 text-xs`}
            style={selectStyle}
            value={teacherId}
            onChange={(e) => setTeacherId(e.target.value)}
            disabled={teachers.length === 0}
          >
            <option value="">{teachers.length === 0 ? "No teachers yet" : "Choose teacher"}</option>
            {teachers.map((t) => (
              <option key={t.id} value={t.id}>
                {t.display_name}
              </option>
            ))}
          </select>
        </div>
        <button type="submit" disabled={busy} className="btn-primary px-3 py-1.5 text-xs font-bold">
          Assign
        </button>
      </form>
      {errors.length > 0 && (
        <div className="mt-2">
          <ErrorBanner errors={errors} />
        </div>
      )}
    </div>
  );
}

function SubjectRow({ subject, onChanged }) {
  const [passMark, setPassMark] = useState(String(subject.pass_mark));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const dirty = Number(passMark) !== Number(subject.pass_mark);

  async function save(event) {
    event.preventDefault();
    if (busy || !dirty) return;
    const value = Number(passMark);
    if (!Number.isFinite(value) || value < 0 || value > 100) {
      setError("Pass mark must be between 0 and 100.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api(`/admin/subjects/${subject.id}`, { method: "PATCH", body: { pass_mark: value } });
      await onChanged();
    } catch (err) {
      setError(errorList(err)[0]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="rounded-lg border border-slate-200 px-3 py-2.5">
      <form onSubmit={save} className="flex flex-wrap items-center gap-2">
        <span className="flex-1 text-sm font-bold text-slate-900">{subject.name}</span>
        <label htmlFor={`sm-${subject.id}`} className="text-xs text-slate-500">
          Pass mark
        </label>
        <input
          id={`sm-${subject.id}`}
          type="number"
          min="0"
          max="100"
          step="0.5"
          className={`${inputClass} w-20 px-2 py-1 text-right font-mono text-xs`}
          value={passMark}
          onChange={(e) => setPassMark(e.target.value)}
        />
        <button
          type="submit"
          disabled={busy || !dirty}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-bold text-slate-700 transition hover:bg-slate-50 disabled:opacity-40"
        >
          {busy ? "Saving…" : "Save"}
        </button>
      </form>
      {error && <p className="mt-1.5 text-xs font-semibold text-red-600">{error}</p>}
    </li>
  );
}

export default function CatalogTab({ classes, subjects, teachers, onChanged }) {
  const [className, setClassName] = useState("");
  const [classYear, setClassYear] = useState(String(new Date().getFullYear()));
  const [classBusy, setClassBusy] = useState(false);
  const [classErrors, setClassErrors] = useState([]);

  const [subjectName, setSubjectName] = useState("");
  const [subjectPass, setSubjectPass] = useState("50");
  const [subjectBusy, setSubjectBusy] = useState(false);
  const [subjectErrors, setSubjectErrors] = useState([]);

  async function addClass(event) {
    event.preventDefault();
    if (classBusy) return;
    setClassBusy(true);
    setClassErrors([]);
    try {
      await api("/admin/classes", {
        method: "POST",
        body: { name: className, year: Number(classYear) },
      });
      setClassName("");
      await onChanged();
    } catch (err) {
      setClassErrors(errorList(err));
    } finally {
      setClassBusy(false);
    }
  }

  async function addSubject(event) {
    event.preventDefault();
    if (subjectBusy) return;
    setSubjectBusy(true);
    setSubjectErrors([]);
    try {
      await api("/admin/subjects", {
        method: "POST",
        body: { name: subjectName, pass_mark: Number(subjectPass) },
      });
      setSubjectName("");
      setSubjectPass("50");
      await onChanged();
    } catch (err) {
      setSubjectErrors(errorList(err));
    } finally {
      setSubjectBusy(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="text-sm font-black text-slate-950">Classes &amp; enrolments</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              {classes.length} class{classes.length === 1 ? "" : "es"}
            </p>
          </div>
        </div>
        <div className="card-body space-y-3">
          {classes.length === 0 && <EmptyState>No classes yet. Add the first one below.</EmptyState>}
          {classes.map((klass) => (
            <ClassRow key={klass.id} klass={klass} subjects={subjects} teachers={teachers} onChanged={onChanged} />
          ))}

          <form onSubmit={addClass} className="space-y-2 rounded-lg border border-dashed border-slate-300 p-4">
            <p className="text-xs font-bold text-slate-700">Add class</p>
            {classErrors.length > 0 && <ErrorBanner errors={classErrors} />}
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-[150px] flex-1">
                <label htmlFor="new-class-name" className={labelClass}>
                  Name
                </label>
                <input
                  id="new-class-name"
                  className={`${inputClass} py-1.5`}
                  value={className}
                  onChange={(e) => setClassName(e.target.value)}
                  placeholder="e.g. Grade 11A"
                  required
                />
              </div>
              <div className="w-24">
                <label htmlFor="new-class-year" className={labelClass}>
                  Year
                </label>
                <input
                  id="new-class-year"
                  type="number"
                  min="1"
                  max="2100"
                  className={`${inputClass} py-1.5`}
                  value={classYear}
                  onChange={(e) => setClassYear(e.target.value)}
                  required
                />
              </div>
              <button type="submit" disabled={classBusy} className="btn-primary px-3 py-1.5 text-xs font-bold">
                {classBusy ? "Adding…" : "Add class"}
              </button>
            </div>
          </form>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="text-sm font-black text-slate-950">Subjects</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              {subjects.length} subject{subjects.length === 1 ? "" : "s"}
            </p>
          </div>
        </div>
        <div className="card-body space-y-3">
          {subjects.length === 0 && <EmptyState>No subjects yet. Add the first one below.</EmptyState>}
          <ul className="space-y-2">
            {subjects.map((s) => (
              <SubjectRow key={s.id} subject={s} onChanged={onChanged} />
            ))}
          </ul>

          <form onSubmit={addSubject} className="space-y-2 rounded-lg border border-dashed border-slate-300 p-4">
            <p className="text-xs font-bold text-slate-700">Add subject</p>
            {subjectErrors.length > 0 && <ErrorBanner errors={subjectErrors} />}
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-[150px] flex-1">
                <label htmlFor="new-subject-name" className={labelClass}>
                  Name
                </label>
                <input
                  id="new-subject-name"
                  className={`${inputClass} py-1.5`}
                  value={subjectName}
                  onChange={(e) => setSubjectName(e.target.value)}
                  placeholder="e.g. Biology"
                  required
                />
              </div>
              <div className="w-28">
                <label htmlFor="new-subject-pass" className={labelClass}>
                  Pass mark (%)
                </label>
                <input
                  id="new-subject-pass"
                  type="number"
                  min="0"
                  max="100"
                  step="0.5"
                  className={`${inputClass} py-1.5`}
                  value={subjectPass}
                  onChange={(e) => setSubjectPass(e.target.value)}
                  required
                />
              </div>
              <button type="submit" disabled={subjectBusy} className="btn-primary px-3 py-1.5 text-xs font-bold">
                {subjectBusy ? "Adding…" : "Add subject"}
              </button>
            </div>
          </form>
        </div>
      </section>
    </div>
  );
}
