import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  Eye,
  Plus,
  Search,
  Trash2,
  Users,
  X,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import { collegeApi, extractErrorMessage } from "../services/api";

const EMPTY_CREATE_FORM = {
  full_name: "",
  student_id: "",
  email: "",
  password: "",
  institution_type: "College",
  department_or_class: "",
  year_or_class: "",
  city: "",
  state: "",
};

export default function ManageStudents() {
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Filters
  const [search, setSearch] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("All");
  const [yearFilter, setYearFilter] = useState("All");

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_CREATE_FORM);
  const [saving, setSaving] = useState(false);

  // Edit modal
  const [editingStudent, setEditingStudent] = useState(null);
  const [editForm, setEditForm] = useState({});

  // Detail/History modal
  const [detailData, setDetailData] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadStudents = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await collegeApi.listStudents({ include_inactive: true });
      setStudents(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load students."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStudents();
  }, []);

  const departments = useMemo(() => {
    const set = new Set(students.map((s) => s.department_or_class).filter(Boolean));
    return ["All", ...Array.from(set)];
  }, [students]);

  const years = useMemo(() => {
    const set = new Set(students.map((s) => s.year_or_class).filter(Boolean));
    return ["All", ...Array.from(set)];
  }, [students]);

  const filteredStudents = useMemo(() => {
    return students.filter((s) => {
      if (departmentFilter !== "All" && s.department_or_class !== departmentFilter) return false;
      if (yearFilter !== "All" && s.year_or_class !== yearFilter) return false;
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        const hit =
          s.full_name.toLowerCase().includes(q) ||
          s.student_id.toLowerCase().includes(q) ||
          s.email.toLowerCase().includes(q);
        if (!hit) return false;
      }
      return true;
    });
  }, [students, departmentFilter, yearFilter, search]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const created = await collegeApi.createStudent(createForm);
      setStudents((prev) => [created, ...prev]);
      setCreateOpen(false);
      setCreateForm(EMPTY_CREATE_FORM);
      setNotice(`Student account created for ${created.full_name} (${created.student_id}).`);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not create student account."));
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (st) => {
    setEditingStudent(st);
    setEditForm({
      full_name: st.full_name,
      institution_type: st.institution_type,
      department_or_class: st.department_or_class,
      year_or_class: st.year_or_class,
      city: st.city,
      state: st.state,
      is_active: st.is_active,
      password: "",
    });
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    if (!editingStudent) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const payload = { ...editForm };
      if (!payload.password) delete payload.password;
      const updated = await collegeApi.updateStudent(editingStudent.id, payload);
      setStudents((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      setEditingStudent(null);
      setNotice(`Updated student details for ${updated.full_name}.`);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update student."));
    } finally {
      setSaving(false);
    }
  };

  const handleDeactivate = async (st) => {
    setError("");
    setNotice("");
    try {
      await collegeApi.deleteStudent(st.id, false);
      setStudents((prev) =>
        prev.map((s) => (s.id === st.id ? { ...s, is_active: false } : s))
      );
      setNotice(`Deactivated account for ${st.full_name}.`);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not deactivate student."));
    }
  };

  const openStudentDetail = async (st) => {
    setDetailLoading(true);
    setDetailData({ student: st, history: [] });
    try {
      const res = await collegeApi.getStudentDetail(st.id);
      setDetailData(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to fetch student history."));
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
            <Users className="h-3.5 w-3.5" />
            Student Administration
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
            Manage Students
          </h1>
          <p className="text-sm text-sage-muted mt-1">
            Create student login credentials, update academic cohorts, and inspect individual sustainability history.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setCreateOpen(true)}
          className="eco-btn-primary self-start sm:self-auto"
        >
          <Plus className="h-4 w-4" />
          Add Student Account
        </button>
      </div>

      {error && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-red-700 border-red-200 bg-red-50 text-sm">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-forest border-emerald-200 bg-emerald-50 text-sm">
          <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{notice}</span>
        </div>
      )}

      {/* Search & Filters */}
      <div className="eco-card p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="relative">
          <Search className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, Student ID, or email..."
            className="eco-input pl-10"
          />
        </div>

        <select
          value={departmentFilter}
          onChange={(e) => setDepartmentFilter(e.target.value)}
          className="eco-input"
          aria-label="Filter by department"
        >
          {departments.map((d) => (
            <option key={d} value={d}>
              {d === "All" ? "All Departments / Classes" : d}
            </option>
          ))}
        </select>

        <select
          value={yearFilter}
          onChange={(e) => setYearFilter(e.target.value)}
          className="eco-input"
          aria-label="Filter by year"
        >
          {years.map((y) => (
            <option key={y} value={y}>
              {y === "All" ? "All Years / Classes" : y}
            </option>
          ))}
        </select>
      </div>

      {/* Students Table */}
      {loading ? (
        <LoadingSpinner label="Loading college students..." />
      ) : (
        <div className="eco-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-sage-border bg-sage/40 text-xs font-bold uppercase tracking-wide text-sage-muted">
                  <th className="py-3.5 px-4">Student</th>
                  <th className="py-3.5 px-4">Student ID</th>
                  <th className="py-3.5 px-4 hidden md:table-cell">Department &amp; Year</th>
                  <th className="py-3.5 px-4 text-right">Points</th>
                  <th className="py-3.5 px-4 text-right">Rank</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-sage-border">
                {filteredStudents.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-sage-muted">
                      No students match your search criteria.
                    </td>
                  </tr>
                ) : (
                  filteredStudents.map((st) => (
                    <tr key={st.id} className="hover:bg-cream/70">
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-3">
                          <Avatar name={st.full_name} src={st.avatar_url} size="sm" />
                          <div className="min-w-0">
                            <p className="font-semibold text-ink truncate">
                              {st.full_name}
                            </p>
                            <p className="text-xs text-sage-muted truncate">{st.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-ink">{st.student_id}</td>
                      <td className="py-3.5 px-4 hidden md:table-cell text-sage-muted">
                        {st.department_or_class} · {st.year_or_class}
                      </td>
                      <td className="py-3.5 px-4 text-right font-bold text-forest">
                        {st.total_points}
                      </td>
                      <td className="py-3.5 px-4 text-right font-semibold text-ink">
                        #{st.rank || "-"}
                      </td>
                      <td className="py-3.5 px-4">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            st.is_active
                              ? "bg-emerald-50 text-forest border border-emerald-200"
                              : "bg-slate-100 text-slate-600 border border-slate-300"
                          }`}
                        >
                          {st.is_active ? "Active" : "Deactivated"}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => openStudentDetail(st)}
                            className="rounded-lg p-1.5 text-forest hover:bg-sage"
                            title="View history"
                          >
                            <Eye className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => openEdit(st)}
                            className="rounded-lg p-1.5 text-ink hover:bg-sage"
                            title="Edit student"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          {st.is_active && (
                            <button
                              type="button"
                              onClick={() => handleDeactivate(st)}
                              className="rounded-lg p-1.5 text-red-700 hover:bg-red-50"
                              title="Deactivate student"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Student Modal */}
      {createOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setCreateOpen(false)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-sage-border mb-4">
              <h2 className="font-display text-xl font-bold text-ink">
                Create Student Account
              </h2>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={createForm.full_name}
                  onChange={(e) => setCreateForm((p) => ({ ...p, full_name: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Student ID / Register No *</label>
                <input
                  type="text"
                  required
                  value={createForm.student_id}
                  onChange={(e) => setCreateForm((p) => ({ ...p, student_id: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Email Address *</label>
                <input
                  type="email"
                  required
                  value={createForm.email}
                  onChange={(e) => setCreateForm((p) => ({ ...p, email: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Initial Password (min 8 chars) *</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={createForm.password}
                  onChange={(e) => setCreateForm((p) => ({ ...p, password: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Institution Type</label>
                <select
                  value={createForm.institution_type}
                  onChange={(e) => setCreateForm((p) => ({ ...p, institution_type: e.target.value }))}
                  className="eco-input"
                >
                  <option value="College">College</option>
                  <option value="School">School</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Department / Class *</label>
                <input
                  type="text"
                  required
                  value={createForm.department_or_class}
                  onChange={(e) => setCreateForm((p) => ({ ...p, department_or_class: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Year of Study *</label>
                <input
                  type="text"
                  required
                  value={createForm.year_or_class}
                  onChange={(e) => setCreateForm((p) => ({ ...p, year_or_class: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">City *</label>
                <input
                  type="text"
                  required
                  value={createForm.city}
                  onChange={(e) => setCreateForm((p) => ({ ...p, city: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-ink mb-1">State *</label>
                <input
                  type="text"
                  required
                  value={createForm.state}
                  onChange={(e) => setCreateForm((p) => ({ ...p, state: e.target.value }))}
                  className="eco-input"
                />
              </div>

              <div className="sm:col-span-2 flex justify-end gap-3 pt-2">
                <button type="button" onClick={() => setCreateOpen(false)} className="eco-btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="eco-btn-primary">
                  {saving ? "Creating..." : "Create Student"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Student Modal */}
      {editingStudent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setEditingStudent(null)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-xl w-full p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-sage-border mb-4">
              <h2 className="font-display text-xl font-bold text-ink">
                Edit Student: {editingStudent.student_id}
              </h2>
              <button
                type="button"
                onClick={() => setEditingStudent(null)}
                className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleUpdate} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={editForm.full_name}
                  onChange={(e) => setEditForm((p) => ({ ...p, full_name: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Department / Class</label>
                <input
                  type="text"
                  required
                  value={editForm.department_or_class}
                  onChange={(e) => setEditForm((p) => ({ ...p, department_or_class: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Year of Study</label>
                <input
                  type="text"
                  required
                  value={editForm.year_or_class}
                  onChange={(e) => setEditForm((p) => ({ ...p, year_or_class: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Account Status</label>
                <select
                  value={editForm.is_active ? "active" : "inactive"}
                  onChange={(e) =>
                    setEditForm((p) => ({ ...p, is_active: e.target.value === "active" }))
                  }
                  className="eco-input"
                >
                  <option value="active">Active</option>
                  <option value="inactive">Deactivated</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">City</label>
                <input
                  type="text"
                  required
                  value={editForm.city}
                  onChange={(e) => setEditForm((p) => ({ ...p, city: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">State</label>
                <input
                  type="text"
                  required
                  value={editForm.state}
                  onChange={(e) => setEditForm((p) => ({ ...p, state: e.target.value }))}
                  className="eco-input"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-ink mb-1">
                  Reset Password (optional, min 8 chars)
                </label>
                <input
                  type="password"
                  minLength={8}
                  value={editForm.password || ""}
                  onChange={(e) => setEditForm((p) => ({ ...p, password: e.target.value }))}
                  placeholder="Leave blank to keep existing password"
                  className="eco-input"
                />
              </div>

              <div className="sm:col-span-2 flex justify-end gap-3 pt-2">
                <button type="button" onClick={() => setEditingStudent(null)} className="eco-btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="eco-btn-primary">
                  {saving ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Individual Student History Modal */}
      {detailData && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setDetailData(null)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-sage-border pb-4">
              <div className="flex items-center gap-3">
                <Avatar name={detailData.student.full_name} size="lg" />
                <div>
                  <h2 className="font-display text-xl font-bold text-ink">
                    {detailData.student.full_name}
                  </h2>
                  <p className="text-xs text-sage-muted">
                    {detailData.student.student_id} · {detailData.student.department_or_class} · Rank #{detailData.student.rank || "-"} · {detailData.student.total_points} pts
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDetailData(null)}
                className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {detailLoading ? (
              <LoadingSpinner label="Loading student activity history..." />
            ) : detailData.history.length === 0 ? (
              <p className="text-sm text-sage-muted py-6 text-center">
                No activity submissions recorded for this student yet.
              </p>
            ) : (
              <div className="space-y-3">
                {detailData.history.map((sub) => (
                  <div key={sub.id} className="rounded-xl border border-sage-border p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink text-sm">{sub.activity_name}</span>
                      <StatusBadge status={sub.verification_status} />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <SubmissionPhoto
                        src={sub.before_image_url}
                        alt="Before"
                        className="h-28 w-full object-cover rounded-lg border border-sage-border"
                      />
                      <SubmissionPhoto
                        src={sub.after_image_url}
                        alt="After"
                        className="h-28 w-full object-cover rounded-lg border border-sage-border"
                      />
                    </div>
                    <p className="text-xs text-sage-muted">
                      Campus Dist: {sub.college_distance_after ?? "-"} m · AI Score:{" "}
                      {sub.cleanliness_improvement_score ?? "N/A"} · Points: +{sub.points_awarded}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
