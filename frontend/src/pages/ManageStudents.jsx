import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  Eye,
  Mail,
  Plus,
  Search,
  Send,
  Trash2,
  Users,
  X,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import { useAuth } from "../context/AuthContext";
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

const INVITE_BADGE_STYLES = {
  Pending: "bg-amber-50 text-amber-800 border-amber-200",
  Sent: "bg-blue-50 text-blue-700 border-blue-200",
  Accepted: "bg-emerald-50 text-forest border-emerald-200",
  Expired: "bg-orange-50 text-orange-800 border-orange-200",
  Failed: "bg-red-50 text-red-700 border-red-200",
};

export default function ManageStudents() {
  const { college } = useAuth();
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Filters
  const [search, setSearch] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("All");
  const [yearFilter, setYearFilter] = useState("All");

  // Create & Invite modal
  const [createOpen, setCreateOpen] = useState(false);
  const [inviteMode, setInviteMode] = useState(true);
  const [createForm, setCreateForm] = useState(EMPTY_CREATE_FORM);
  const [saving, setSaving] = useState(false);
  const [resendingId, setResendingId] = useState(null);

  // Edit modal
  const [editingStudent, setEditingStudent] = useState(null);
  const [editForm, setEditForm] = useState({});

  // Detail/History modal
  const [detailData, setDetailData] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [removingSubId, setRemovingSubId] = useState(null);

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
      if (inviteMode) {
        const { password: _unused, ...invitePayload } = createForm;
        const res = await collegeApi.inviteStudent(invitePayload);
        setStudents((prev) => [res.student, ...prev]);
        setCreateOpen(false);
        setCreateForm(EMPTY_CREATE_FORM);
        if (res.email_sent) {
          setNotice(res.message);
        } else {
          setError(res.message || "Student saved as pending, but invitation email failed to send.");
        }
      } else {
        const created = await collegeApi.createStudent(createForm);
        setStudents((prev) => [created, ...prev]);
        setCreateOpen(false);
        setCreateForm(EMPTY_CREATE_FORM);
        setNotice(`Student account created for ${created.full_name} (${created.student_id}).`);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Could not add student."));
    } finally {
      setSaving(false);
    }
  };

  const handleResendInvitation = async (st) => {
    if (
      !window.confirm(
        `Send a fresh 1-hour activation link to ${st.full_name} (${st.email})? Any previous unused link will be invalidated.`
      )
    ) {
      return;
    }
    setResendingId(st.id);
    setError("");
    setNotice("");
    try {
      const res = await collegeApi.resendInvitation(st.id);
      setStudents((prev) => prev.map((s) => (s.id === st.id ? res.student : s)));
      if (res.email_sent) {
        setNotice(res.message);
      } else {
        setError(res.message || "Failed to resend invitation email.");
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Could not resend invitation."));
    } finally {
      setResendingId(null);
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

  const handleRemoveStudentSubmission = async (sub) => {
    const ptsNote =
      sub.points_awarded > 0
        ? ` This will deduct ${sub.points_awarded} pts from ${detailData.student.full_name}.`
        : "";
    if (!window.confirm(`Remove "${sub.activity_name}" for ${detailData.student.full_name}?${ptsNote}`)) {
      return;
    }
    setRemovingSubId(sub.id);
    setError("");
    setNotice("");
    try {
      const res = await collegeApi.deleteSubmission(sub.id);
      setNotice(
        `Removed "${sub.activity_name}" for ${detailData.student.full_name}${
          res.points_revoked > 0 ? ` (-${res.points_revoked} pts deducted)` : ""
        }.`
      );
      const refreshed = await collegeApi.getStudentDetail(detailData.student.id);
      setDetailData(refreshed);
      await loadStudents();
    } catch (err) {
      setError(extractErrorMessage(err, "Could not remove activity."));
    } finally {
      setRemovingSubId(null);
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
          onClick={() => {
            setCreateForm({
              ...EMPTY_CREATE_FORM,
              city: college?.city || "",
              state: college?.state || "",
            });
            setCreateOpen(true);
          }}
          className="eco-btn-primary self-start sm:self-auto"
        >
          <Plus className="h-4 w-4" />
          Add Student &amp; Send Invitation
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
              {d === "All" ? "All Departments" : d}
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
              {y === "All" ? "All Years" : y}
            </option>
          ))}
        </select>
      </div>

      {/* Students Table */}
      {loading ? (
        <LoadingSpinner label="Loading college students..." />
      ) : (
        <div className="eco-card overflow-hidden">
          <div className="max-h-[430px] overflow-y-auto overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead className="sticky top-0 z-10 bg-sage/95 backdrop-blur-sm">
                <tr className="border-b border-sage-border bg-sage/40 text-xs font-bold uppercase tracking-wide text-sage-muted">
                  <th className="py-3.5 px-4">Student</th>
                  <th className="py-3.5 px-4">Student ID</th>
                  <th className="py-3.5 px-4 hidden md:table-cell">Department &amp; Year</th>
                  <th className="py-3.5 px-4 text-right">Points</th>
                  <th className="py-3.5 px-4 text-right">Rank</th>
                  <th className="py-3.5 px-4">Invitation / Status</th>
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
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                !st.is_active
                                  ? "bg-slate-100 text-slate-600 border border-slate-300"
                                  : st.account_status === "pending"
                                  ? "bg-amber-50 text-amber-800 border border-amber-200"
                                  : "bg-emerald-50 text-forest border border-emerald-200"
                              }`}
                            >
                              {!st.is_active
                                ? "Deactivated"
                                : st.account_status === "pending"
                                ? "Pending Activation"
                                : "Active"}
                            </span>
                            {st.invitation_status && (
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold border ${
                                  INVITE_BADGE_STYLES[st.invitation_status] ||
                                  "bg-cream text-ink border-sage-border"
                                }`}
                              >
                                Invite: {st.invitation_status}
                              </span>
                            )}
                          </div>
                          {st.invitation_created_at && (
                            <p className="text-[11px] text-sage-muted">
                              Invited {new Date(st.invitation_created_at).toLocaleDateString()}
                            </p>
                          )}
                          {st.invitation_status === "Failed" && st.invitation_last_error && (
                            <p className="text-[11px] text-red-700 max-w-[220px] truncate" title={st.invitation_last_error}>
                              {st.invitation_last_error}
                            </p>
                          )}
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {(st.account_status === "pending" ||
                            ["Pending", "Sent", "Expired", "Failed"].includes(st.invitation_status)) && (
                            <button
                              type="button"
                              disabled={resendingId === st.id}
                              onClick={() => handleResendInvitation(st)}
                              className="rounded-lg p-1.5 text-blue-700 hover:bg-blue-50 disabled:opacity-50"
                              title="Resend email invitation"
                            >
                              <Mail className={`h-4 w-4 ${resendingId === st.id ? "animate-pulse" : ""}`} />
                            </button>
                          )}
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
              <div>
                <h2 className="font-display text-xl font-bold text-ink">
                  {inviteMode ? "Add Student & Send Email Invitation" : "Create Student Account"}
                </h2>
                {college?.college_name && (
                  <p className="text-xs text-sage-muted mt-0.5">
                    College: <strong className="text-forest">{college.college_name}</strong>
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mb-4 rounded-xl bg-sage/45 border border-sage-border p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-ink font-medium">
                {inviteMode
                  ? "Student receives a 1-hour activation link via Gmail SMTP to set their own password."
                  : "Manual mode: set an initial password directly without sending an email."}
              </span>
              <button
                type="button"
                onClick={() => setInviteMode((m) => !m)}
                className="font-semibold text-forest hover:underline shrink-0"
              >
                {inviteMode ? "Use manual password instead" : "Switch to Email Invitation"}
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
              {!inviteMode && (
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
              )}
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Institution Type</label>
                <input
                  type="text"
                  readOnly
                  value="College"
                  className="eco-input bg-sage/35 text-ink font-medium cursor-not-allowed"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">Department *</label>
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
                  {inviteMode ? (
                    <>
                      <Send className="h-4 w-4" />
                      {saving ? "Sending Invitation..." : "Add Student & Send Invitation"}
                    </>
                  ) : saving ? (
                    "Creating..."
                  ) : (
                    "Create Student"
                  )}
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
                <label className="block text-xs font-semibold text-ink mb-1">Department</label>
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
                      <div className="flex items-center gap-2">
                        <StatusBadge status={sub.verification_status} />
                        <button
                          type="button"
                          disabled={removingSubId === sub.id}
                          onClick={() => handleRemoveStudentSubmission(sub)}
                          className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
                          title="Remove this student's activity"
                        >
                          <Trash2 className="h-3 w-3" />
                          Remove
                        </button>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <SubmissionPhoto
                        src={sub.before_image_url}
                        alt="Before"
                        fit="contain"
                        zoomable={true}
                        className="h-36 w-full rounded-lg border border-sage-border bg-ink/5"
                      />
                      <SubmissionPhoto
                        src={sub.after_image_url}
                        alt="After"
                        fit="contain"
                        zoomable={true}
                        className="h-36 w-full rounded-lg border border-sage-border bg-ink/5"
                      />
                    </div>
                    <p className="text-xs text-sage-muted">
                      Campus Dist: {sub.college_distance_after ?? "-"} m · AI Score:{" "}
                      {sub.improvement_score ?? sub.activity_verification_score ?? sub.cleanliness_improvement_score ?? "N/A"} · Points: +{sub.points_awarded}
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
