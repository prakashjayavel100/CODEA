import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, Building2, Leaf, Lock, Mail, MapPin, Users } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";

export default function CollegeLogin() {
  const { isAuthenticated, role, loginCollege } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to={role === "college_admin" ? "/college/dashboard" : "/dashboard"} replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError("Please enter your college administrator email and password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginCollege({ email: email.trim(), password });
      navigate("/college/dashboard", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to sign in. Check your college administrator credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream flex flex-col lg:flex-row">
      <div className="lg:w-1/2 relative overflow-hidden bg-forest-dark text-white flex flex-col justify-between p-8 sm:p-12">
        <img
          src="/images/banner-forest.png"
          alt="Campus greenery"
          className="absolute inset-0 h-full w-full object-cover opacity-30"
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-white/15 border border-white/25 flex items-center justify-center">
            <Building2 className="h-5 w-5 text-white" />
          </div>
          <div>
            <p className="font-display font-bold text-lg leading-tight">Green Education Platform</p>
            <p className="text-xs text-emerald-100">College Administration &amp; Geofence Portal</p>
          </div>
        </div>

        <div className="relative z-10 my-12 max-w-lg">
          <span className="inline-block rounded-full bg-white/15 border border-white/25 px-3.5 py-1 text-xs font-medium text-emerald-50 mb-4">
            College Admin Portal
          </span>
          <h1 className="font-display text-3xl sm:text-4xl font-bold leading-tight mb-4">
            Manage campus boundaries, students, and sustainability outcomes.
          </h1>
          <p className="text-sm sm:text-base text-emerald-50/90 leading-relaxed">
            Configure your institution&apos;s exact GPS coordinates and permitted radius on the Leaflet map, create student accounts, and monitor automated AI &amp; GPS verifications in real time.
          </p>
        </div>

        <div className="relative z-10 grid grid-cols-2 gap-4 border-t border-white/20 pt-6 text-xs">
          <div className="flex items-start gap-2">
            <MapPin className="h-4 w-4 text-emerald-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Campus Geofence</p>
              <p className="text-emerald-100/85">Default 300m radius map</p>
            </div>
          </div>
          <div className="flex items-start gap-2">
            <Users className="h-4 w-4 text-emerald-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Student Accounts</p>
              <p className="text-emerald-100/85">Manage &amp; monitor cohorts</p>
            </div>
          </div>
        </div>
      </div>

      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md eco-card p-7 sm:p-9 space-y-6">
          <div>
            <h2 className="font-display text-2xl font-bold text-ink">College Admin Login</h2>
            <p className="text-sm text-sage-muted mt-1">
              Sign in with your registered institution administrator credentials.
            </p>
          </div>

          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700">
              <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="admin-email" className="block text-xs font-semibold text-ink mb-1.5">
                Administrator Email
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="admin-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@college.edu"
                  className="eco-input pl-10"
                />
              </div>
            </div>

            <div>
              <label htmlFor="admin-password" className="block text-xs font-semibold text-ink mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="admin-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter administrator password"
                  className="eco-input pl-10"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="eco-btn-primary w-full py-3 mt-2">
              <span>{submitting ? "Signing in..." : "Sign In to College Portal"}</span>
              {!submitting && <ArrowRight className="h-4 w-4" />}
            </button>
          </form>

          <div className="pt-3 border-t border-sage-border flex items-center justify-between text-xs">
            <span className="text-sage-muted">Are you a student?</span>
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 font-semibold text-forest hover:underline"
            >
              <Leaf className="h-3.5 w-3.5" />
              Back to Student Login
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
