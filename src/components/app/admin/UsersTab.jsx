import { useMemo, useState } from "react";
import { api } from "../../../lib/api";
import { errorList, shortDate } from "../../../lib/format";
import { EmptyState, ErrorBanner, Modal, inputClass, labelClass, selectClass, selectStyle } from "../ui";

const ROLE_BADGE = {
  admin: "bg-purple-50 text-purple-700",
  teacher: "bg-sky-50 text-sky-700",
  student: "bg-slate-100 text-slate-600",
};

const EMPTY_CREATE = { role: "student", display_name: "", email: "", password: "", class_id: "", student_number: "" };

export default function UsersTab({ users, classes, onChanged }) {
  const [roleFilter, setRoleFilter] = useState("all");
  const [search, setSearch] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_CREATE);
  const [errors, setErrors] = useState([]);
  const [saving, setSaving] = useState(false);

  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({ display_name: "", password: "", class_id: "", student_number: "" });
  const [editErrors, setEditErrors] = useState([]);
  const [editSaving, setEditSaving] = useState(false);

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== "all" && u.role !== roleFilter) return false;
      if (!q) return true;
      return (
        u.display_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        (u.student?.student_number || "").toLowerCase().includes(q)
      );
    });
  }, [users, roleFilter, search]);

  function openCreate() {
    setForm({ ...EMPTY_CREATE, class_id: classes.length ? String(classes[0].id) : "" });
    setErrors([]);
    setCreateOpen(true);
  }

  async function submitCreate(event) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setErrors([]);
    try {
      const body = {
        role: form.role,
        display_name: form.display_name,
        email: form.email,
        password: form.password,
      };
      if (form.role === "student") {
        body.class_id = form.class_id ? Number(form.class_id) : null;
        body.student_number = form.student_number;
      }
      await api("/admin/users", { method: "POST", body });
      setCreateOpen(false);
      setForm(EMPTY_CREATE);
      await onChanged();
    } catch (err) {
      setErrors(errorList(err));
    } finally {
      setSaving(false);
    }
  }

  function openEdit(user) {
    setEditing(user);
    setEditForm({
      display_name: user.display_name,
      password: "",
      class_id: user.student ? String(user.student.class_id) : "",
      student_number: user.student ? user.student.student_number : "",
    });
    setEditErrors([]);
  }

  async function submitEdit(event) {
    event.preventDefault();
    if (editSaving || !editing) return;
    const body = {};
    if (editForm.display_name.trim() !== editing.display_name) body.display_name = editForm.display_name;
    if (editForm.password) body.password = editForm.password;
    if (editing.role === "student") {
      const cid = editForm.class_id ? Number(editForm.class_id) : null;
      if (cid !== null && cid !== editing.student?.class_id) body.class_id = cid;
      const sn = editForm.student_number.trim();
      if (sn && sn !== (editing.student?.student_number || "")) body.student_number = sn;
    }
    if (Object.keys(body).length === 0) {
      setEditErrors(["No changes to save."]);
      return;
    }
    setEditSaving(true);
    setEditErrors([]);
    try {
      await api(`/admin/users/${editing.id}`, { method: "PATCH", body });
      setEditing(null);
      await onChanged();
    } catch (err) {
      setEditErrors(errorList(err));
    } finally {
      setEditSaving(false);
    }
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="text-sm font-black text-slate-950">Users</h2>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {users.length} account{users.length === 1 ? "" : "s"}
          </p>
        </div>
        <button type="button" onClick={openCreate} className="btn-primary px-3 py-1.5 text-xs font-bold">
          New user
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-5 py-3">
        <select
          aria-label="Filter by role"
          className={`${selectClass} w-auto py-1.5`}
          style={selectStyle}
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
        >
          <option value="all">All roles</option>
          <option value="admin">Admins</option>
          <option value="teacher">Teachers</option>
          <option value="student">Students</option>
        </select>
        <input
          aria-label="Search users"
          className={`${inputClass} w-56 py-1.5`}
          placeholder="Search name, email or number"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {visible.length === 0 ? (
        <div className="card-body">
          <EmptyState>No users match this filter.</EmptyState>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-2.5">Name</th>
                <th className="px-3 py-2.5">Email</th>
                <th className="px-3 py-2.5">Role</th>
                <th className="px-3 py-2.5">Class · Number</th>
                <th className="px-5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {visible.map((u) => (
                <tr key={u.id} className="border-b border-slate-50 last:border-0">
                  <td className="px-5 py-2.5">
                    <p className="font-bold text-slate-900">{u.display_name}</p>
                    <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                      Joined {shortDate(u.created_at)}
                    </p>
                  </td>
                  <td className="px-3 py-2.5 text-slate-600">{u.email}</td>
                  <td className="px-3 py-2.5">
                    <span
                      className={`inline-flex rounded px-2 py-0.5 text-xs font-bold capitalize ${
                        ROLE_BADGE[u.role] || "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {u.role}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-slate-600">
                    {u.student ? (
                      <>
                        {u.student.class_name || "—"}
                        <span className="ml-2 font-mono text-xs text-slate-400">{u.student.student_number}</span>
                      </>
                    ) : (
                      <span className="text-slate-300">—</span>
                    )}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => openEdit(u)}
                      aria-label={`Edit ${u.display_name}`}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={createOpen} title="New user" onClose={() => setCreateOpen(false)}>
        <form onSubmit={submitCreate} className="space-y-4">
          {errors.length > 0 && <ErrorBanner errors={errors} />}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="nu-role" className={labelClass}>
                Role
              </label>
              <select
                id="nu-role"
                className={selectClass}
                style={selectStyle}
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="student">Student</option>
                <option value="teacher">Teacher</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <div>
              <label htmlFor="nu-name" className={labelClass}>
                Display name
              </label>
              <input
                id="nu-name"
                className={inputClass}
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="nu-email" className={labelClass}>
                Email
              </label>
              <input
                id="nu-email"
                type="email"
                className={inputClass}
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
              />
            </div>
            <div>
              <label htmlFor="nu-password" className={labelClass}>
                Password
              </label>
              <input
                id="nu-password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                className={inputClass}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                required
              />
            </div>
          </div>
          {form.role === "student" && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="nu-class" className={labelClass}>
                  Class
                </label>
                <select
                  id="nu-class"
                  className={selectClass}
                  style={selectStyle}
                  value={form.class_id}
                  onChange={(e) => setForm({ ...form, class_id: e.target.value })}
                  required
                >
                  {classes.length === 0 && <option value="">No classes yet</option>}
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="nu-number" className={labelClass}>
                  Student number
                </label>
                <input
                  id="nu-number"
                  className={inputClass}
                  value={form.student_number}
                  onChange={(e) => setForm({ ...form, student_number: e.target.value })}
                  required
                />
              </div>
            </div>
          )}
          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary text-xs font-bold">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary text-xs font-bold">
              {saving ? "Creating…" : "Create user"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={editing !== null}
        title={editing ? `Edit ${editing.display_name}` : "Edit user"}
        onClose={() => setEditing(null)}
      >
        {editing && (
          <form onSubmit={submitEdit} className="space-y-4">
            {editErrors.length > 0 && <ErrorBanner errors={editErrors} />}
            <p className="-mt-1 text-xs text-slate-500">
              {editing.email} · <span className="capitalize">{editing.role}</span>
            </p>
            <div>
              <label htmlFor="eu-name" className={labelClass}>
                Display name
              </label>
              <input
                id="eu-name"
                className={inputClass}
                value={editForm.display_name}
                onChange={(e) => setEditForm({ ...editForm, display_name: e.target.value })}
                required
              />
            </div>
            <div>
              <label htmlFor="eu-password" className={labelClass}>
                New password
              </label>
              <input
                id="eu-password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                className={inputClass}
                placeholder="Leave blank to keep current"
                value={editForm.password}
                onChange={(e) => setEditForm({ ...editForm, password: e.target.value })}
              />
            </div>
            {editing.role === "student" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="eu-class" className={labelClass}>
                    Class
                  </label>
                  <select
                    id="eu-class"
                    className={selectClass}
                    style={selectStyle}
                    value={editForm.class_id}
                    onChange={(e) => setEditForm({ ...editForm, class_id: e.target.value })}
                  >
                    {classes.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="eu-number" className={labelClass}>
                    Student number
                  </label>
                  <input
                    id="eu-number"
                    className={inputClass}
                    value={editForm.student_number}
                    onChange={(e) => setEditForm({ ...editForm, student_number: e.target.value })}
                  />
                </div>
              </div>
            )}
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setEditing(null)} className="btn-secondary text-xs font-bold">
                Cancel
              </button>
              <button type="submit" disabled={editSaving} className="btn-primary text-xs font-bold">
                {editSaving ? "Saving…" : "Save changes"}
              </button>
            </div>
          </form>
        )}
      </Modal>
    </section>
  );
}
