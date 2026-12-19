import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Building2, Camera, CheckCircle2, Crosshair, Lock, MapPin, Save } from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { useAuth } from "../context/AuthContext";
import { collegeApi, extractErrorMessage } from "../services/api";
import { formatCoords, getBestEffortCurrentPosition, reverseGeocodeCoords } from "../utils/geo";

export default function CollegeProfile() {
  const { setCollege } = useAuth();
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({
    college_name: "",
    college_email: "",
    admin_name: "",
    address: "",
    city: "",
    state: "",
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);
  const [updatingGps, setUpdatingGps] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await collegeApi.getMe();
        if (!active) return;
        setProfile(res);
        setCollege(res);
        setForm({
          college_name: res.college_name || "",
          college_email: res.college_email || "",
          admin_name: res.admin_name || "",
          address: res.address || "",
          city: res.city || "",
          state: res.state || "",
        });
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Unable to load college profile."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [setCollege]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await collegeApi.updateMe(form);
      setProfile(updated);
      setCollege(updated);
      setSuccess("College profile updated successfully.");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update college profile."));
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploadingAvatar(true);
    setError("");
    setSuccess("");
    try {
      const fd = new FormData();
      fd.append("avatar", file);
      const updated = await collegeApi.uploadAvatar(fd);
      setProfile(updated);
      setCollege(updated);
      setSuccess("Admin profile photo updated.");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not upload profile photo."));
    } finally {
      setUploadingAvatar(false);
    }
  };

  const handleSyncGps = async () => {
    setUpdatingGps(true);
    setError("");
    setSuccess("");
    try {
      const pos = await getBestEffortCurrentPosition();
      const nextLat = Number(pos.latitude.toFixed(6));
      const nextLng = Number(pos.longitude.toFixed(6));
      const resolved = await reverseGeocodeCoords(nextLat, nextLng);

      const safeRadius = Math.min(5000, Math.max(50, Number(profile?.allowed_radius_meters) || 300));
      const safeAccuracy = Math.min(1000, Math.max(20, Number(profile?.max_gps_accuracy_meters) || 300));

      await collegeApi.updateLocation({
        latitude: nextLat,
        longitude: nextLng,
        allowed_radius_meters: safeRadius,
        max_gps_accuracy_meters: safeAccuracy,
        address: resolved?.address && resolved.address.length >= 3 ? resolved.address : undefined,
        city: resolved?.city && resolved.city.length >= 2 ? resolved.city : undefined,
        state: resolved?.state && resolved.state.length >= 2 ? resolved.state : undefined,
      });

      const refreshed = await collegeApi.getMe();
      setProfile(refreshed);
      setCollege(refreshed);
      setForm({
        college_name: refreshed.college_name || "",
        college_email: refreshed.college_email || "",
        admin_name: refreshed.admin_name || "",
        address: refreshed.address || "",
        city: refreshed.city || "",
        state: refreshed.state || "",
      });
      setSuccess(
        `Campus location synced to GPS (${refreshed.latitude.toFixed(5)}, ${refreshed.longitude.toFixed(5)}) — ${refreshed.address}, ${refreshed.city}.`
      );
    } catch (err) {
      setError(
        err?.response
          ? extractErrorMessage(err, "Could not update GPS location.")
          : err?.message || "Could not read your current GPS location."
      );
    } finally {
      setUpdatingGps(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading college profile..." />;
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <Building2 className="h-3.5 w-3.5" />
          Institution Details
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          College Profile
        </h1>
      </div>

      {profile && (
        <div className="eco-card p-6 flex flex-col md:flex-row md:items-center justify-between gap-5">
          <div className="flex items-center gap-4">
            <Avatar
              name={profile.admin_name || profile.college_name}
              src={profile.avatar_url}
              size="xl"
            />
            <div className="space-y-1.5">
              <div>
                <h2 className="font-display text-xl font-bold text-ink">{profile.admin_name}</h2>
                <p className="text-sm text-sage-muted">
                  {profile.college_name} · {profile.college_code}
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

          <div className="rounded-xl border border-sage-border bg-cream/75 p-4 space-y-2 text-xs min-w-[240px]">
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-forest inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" />
                Campus GPS Location
              </span>
              <Link to="/college/location" className="text-forest font-semibold hover:underline">
                Map Settings →
              </Link>
            </div>
            <p className="font-mono text-ink font-semibold">
              {formatCoords(profile.latitude, profile.longitude)} ·{" "}
              {Math.round(profile.allowed_radius_meters || 300)} m zone
            </p>
            <p className="text-sage-muted truncate">
              {profile.address}, {profile.city}, {profile.state}
            </p>
            <button
              type="button"
              disabled={updatingGps}
              onClick={handleSyncGps}
              className="eco-btn-secondary w-full text-xs py-1.5"
            >
              <Crosshair className="h-3.5 w-3.5" />
              {updatingGps ? "Syncing GPS..." : "Use My Current GPS"}
            </button>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="eco-card p-6 sm:p-7 space-y-5">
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
          <div>
            <label className="block text-xs font-semibold text-sage-muted mb-1.5">
              College Code (Locked)
            </label>
            <div className="relative">
              <input
                type="text"
                readOnly
                disabled
                value={profile?.college_code || ""}
                className="eco-input bg-sage/40 text-sage-muted cursor-not-allowed pr-9"
              />
              <Lock className="h-4 w-4 text-sage-muted absolute right-3 top-1/2 -translate-y-1/2" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-sage-muted mb-1.5">
              Administrator Login Email (Locked)
            </label>
            <div className="relative">
              <input
                type="email"
                readOnly
                disabled
                value={profile?.admin_email || ""}
                className="eco-input bg-sage/40 text-sage-muted cursor-not-allowed pr-9"
              />
              <Lock className="h-4 w-4 text-sage-muted absolute right-3 top-1/2 -translate-y-1/2" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">College Name</label>
            <input
              type="text"
              required
              value={form.college_name}
              onChange={(e) => setForm((p) => ({ ...p, college_name: e.target.value }))}
              className="eco-input"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">Official College Email</label>
            <input
              type="email"
              required
              value={form.college_email}
              onChange={(e) => setForm((p) => ({ ...p, college_email: e.target.value }))}
              className="eco-input"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">Administrator Name</label>
            <input
              type="text"
              required
              value={form.admin_name}
              onChange={(e) => setForm((p) => ({ ...p, admin_name: e.target.value }))}
              className="eco-input"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">Address</label>
            <input
              type="text"
              required
              value={form.address}
              onChange={(e) => setForm((p) => ({ ...p, address: e.target.value }))}
              className="eco-input"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">City</label>
            <input
              type="text"
              required
              value={form.city}
              onChange={(e) => setForm((p) => ({ ...p, city: e.target.value }))}
              className="eco-input"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">State</label>
            <input
              type="text"
              required
              value={form.state}
              onChange={(e) => setForm((p) => ({ ...p, state: e.target.value }))}
              className="eco-input"
            />
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button type="submit" disabled={saving} className="eco-btn-primary">
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving..." : "Save College Profile"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
