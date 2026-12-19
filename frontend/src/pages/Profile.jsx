import { useEffect, useState } from "react";
import { AlertCircle, Camera, CheckCircle2, Lock, Save, User } from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, studentApi } from "../services/api";

export default function Profile() {
  const { setStudent } = useAuth();
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({
    full_name: "",
    department_or_class: "",
    year_or_class: "",
    city: "",
    state: "",
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await studentApi.getProfile();
        if (!active) return;
        setProfile(res);
        setStudent(res);
        setForm({
          full_name: res.full_name || "",
          department_or_class: res.department_or_class || "",
          year_or_class: res.year_or_class || "",
          city: res.city || "",
          state: res.state || "",
        });
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Could not load your profile."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [setStudent]);

  const handleChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const updated = await studentApi.updateProfile(form);
      setProfile(updated);
      setStudent(updated);
      setSuccess("Profile updated successfully.");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update profile."));
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    setSuccess("");
    setUploadingAvatar(true);
    try {
      const fd = new FormData();
      fd.append("avatar", file);
      const updated = await studentApi.uploadAvatar(fd);
      setProfile(updated);
      setStudent(updated);
      setSuccess("Profile photo updated — now visible on your profile and leaderboard.");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not upload profile photo."));
    } finally {
      setUploadingAvatar(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading your student profile..." />;
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <User className="h-3.5 w-3.5" />
          Student Profile
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          My Profile
        </h1>
      </div>

      {profile && (
        <div className="eco-card p-6 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-4">
            <Avatar name={profile.full_name} src={profile.avatar_url} size="xl" />
            <div className="space-y-1.5">
              <div>
                <h2 className="font-display text-xl font-bold text-ink">{profile.full_name}</h2>
                <p className="text-sm text-sage-muted">
                  {profile.college_name} · College Student
                </p>
                <p className="text-xs text-sage-muted mt-0.5">
                  Joined {new Date(profile.created_at).toLocaleDateString()}
                </p>
              </div>
              <label className="inline-flex items-center gap-1.5 rounded-lg border border-sage-border bg-cream hover:bg-sage px-3 py-1.5 text-xs font-semibold text-forest cursor-pointer">
                <Camera className="h-3.5 w-3.5" />
                <span>{uploadingAvatar ? "Uploading..." : "Upload Profile Photo"}</span>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  disabled={uploadingAvatar}
                  onChange={handleAvatarUpload}
                  className="hidden"
                />
              </label>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4 border-t md:border-t-0 md:border-l border-sage-border pt-4 md:pt-0 md:pl-6 text-center">
            <div>
              <p className="font-display text-xl font-bold text-forest">{profile.total_points}</p>
              <p className="text-[11px] text-sage-muted">Total Points</p>
            </div>
            <div>
              <p className="font-display text-xl font-bold text-ink">{profile.completed_activities}</p>
              <p className="text-[11px] text-sage-muted">Completed</p>
            </div>
            <div>
              <p className="font-display text-xl font-bold text-ink">#{profile.rank || "-"}</p>
              <p className="text-[11px] text-sage-muted">Current Rank</p>
            </div>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="eco-card p-6 sm:p-7 space-y-5">
        <div className="border-b border-sage-border pb-3">
          <h3 className="font-display text-lg font-bold text-ink">Personal &amp; Academic Details</h3>
          <p className="text-xs text-sage-muted mt-0.5">
            College affiliation, Student ID, and Email are managed by your college administrator.
          </p>
        </div>

        {error && (
          <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700">
            <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-forest">
            <CheckCircle2 className="h-4.5 w-4.5 shrink-0 mt-0.5" />
            <span>{success}</span>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-sage-muted mb-1.5">
              Registered College (Locked)
            </label>
            <div className="relative">
              <input
                type="text"
                readOnly
                disabled
                value={profile?.college_name || ""}
                className="eco-input bg-sage/40 text-sage-muted cursor-not-allowed pr-9"
              />
              <Lock className="h-4 w-4 text-sage-muted absolute right-3 top-1/2 -translate-y-1/2" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-sage-muted mb-1.5">
              Student ID / Register Number (Locked)
            </label>
            <div className="relative">
              <input
                type="text"
                readOnly
                disabled
                value={profile?.student_id || ""}
                className="eco-input bg-sage/40 text-sage-muted cursor-not-allowed pr-9"
              />
              <Lock className="h-4 w-4 text-sage-muted absolute right-3 top-1/2 -translate-y-1/2" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-sage-muted mb-1.5">
              Email Address (Locked)
            </label>
            <div className="relative">
              <input
                type="email"
                readOnly
                disabled
                value={profile?.email || ""}
                className="eco-input bg-sage/40 text-sage-muted cursor-not-allowed pr-9"
              />
              <Lock className="h-4 w-4 text-sage-muted absolute right-3 top-1/2 -translate-y-1/2" />
            </div>
          </div>

          <div>
            <label htmlFor="prof-name" className="block text-xs font-semibold text-ink mb-1.5">
              Full Name
            </label>
            <input
              id="prof-name"
              type="text"
              required
              value={form.full_name}
              onChange={handleChange("full_name")}
              className="eco-input"
            />
          </div>

          <div>
            <label htmlFor="prof-dept" className="block text-xs font-semibold text-ink mb-1.5">
              Department
            </label>
            <input
              id="prof-dept"
              type="text"
              required
              value={form.department_or_class}
              onChange={handleChange("department_or_class")}
              className="eco-input"
            />
          </div>

          <div>
            <label htmlFor="prof-year" className="block text-xs font-semibold text-ink mb-1.5">
              Year of Study
            </label>
            <input
              id="prof-year"
              type="text"
              required
              value={form.year_or_class}
              onChange={handleChange("year_or_class")}
              className="eco-input"
            />
          </div>

          <div>
            <label htmlFor="prof-city" className="block text-xs font-semibold text-ink mb-1.5">
              City
            </label>
            <input
              id="prof-city"
              type="text"
              required
              value={form.city}
              onChange={handleChange("city")}
              className="eco-input"
            />
          </div>

          <div>
            <label htmlFor="prof-state" className="block text-xs font-semibold text-ink mb-1.5">
              State
            </label>
            <input
              id="prof-state"
              type="text"
              required
              value={form.state}
              onChange={handleChange("state")}
              className="eco-input"
            />
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button type="submit" disabled={saving} className="eco-btn-primary">
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving Changes..." : "Save Profile Changes"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
