import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, Building2, Camera, Leaf, Lock, Mail, MapPin } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";

export default function StudentLogin() {
  const { isAuthenticated, role, loginStudent } = useAuth();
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
      setError("Please enter both your student email and password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginStudent({ email: email.trim(), password });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to sign in. Please verify your college-issued credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream flex flex-col lg:flex-row">
      <div className="lg:w-1/2 relative overflow-hidden bg-forest text-white flex flex-col justify-between p-8 sm:p-12">
        <img
          src="/images/banner-forest.png"
          alt="Sunlit green college campus"
          className="absolute inset-0 h-full w-full object-cover opacity-35"
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-white/15 backdrop-blur-sm border border-white/25 flex items-center justify-center">
            <Leaf className="h-5 w-5 text-white" />
          </div>
          <div>
            <p className="font-display font-bold text-lg leading-tight">Green Education Platform</p>
            <p className="text-xs text-emerald-100">GPS-Verified Campus Sustainability</p>
          </div>
        </div>

        <div className="relative z-10 my-12 max-w-lg">
          <span className="inline-block rounded-full bg-white/15 border border-white/25 px-3.5 py-1 text-xs font-medium text-emerald-50 mb-4">
            Student Sustainability Portal
          </span>
          <h1 className="font-display text-3xl sm:text-4xl font-bold leading-tight mb-4">
            Real environmental action, verified right on your campus.
          </h1>
          <p className="text-sm sm:text-base text-emerald-50/90 leading-relaxed">
            Capture before-and-after photographs using the in-app GPS camera, receive instant AI verification, earn badges, and represent your college on the live leaderboard.
          </p>
        </div>

        <div className="relative z-10 grid grid-cols-3 gap-4 border-t border-white/20 pt-6 text-xs">
          <div className="flex items-start gap-2">
            <Camera className="h-4 w-4 text-emerald-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">GPS Camera</p>
              <p className="text-emerald-100/85">Before &amp; After proof</p>
            </div>
          </div>
          <div className="flex items-start gap-2">
            <MapPin className="h-4 w-4 text-emerald-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Campus Fence</p>
              <p className="text-emerald-100/85">300m verified zone</p>
            </div>
          </div>
          <div className="flex items-start gap-2">
            <Leaf className="h-4 w-4 text-emerald-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Auto Points</p>
              <p className="text-emerald-100/85">Instant AI grading</p>
            </div>
          </div>
        </div>
      </div>

      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md eco-card p-7 sm:p-9 space-y-6">
          <div>
            <h2 className="font-display text-2xl font-bold text-ink">Student Login</h2>
            <p className="text-sm text-sage-muted mt-1">
              Sign in with the email and password issued by your college administrator.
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
              <label htmlFor="student-email" className="block text-xs font-semibold text-ink mb-1.5">
                Student Email Address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="student-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@college.edu"
                  className="eco-input pl-10"
                />
              </div>
            </div>

            <div>
              <label htmlFor="student-password" className="block text-xs font-semibold text-ink mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="student-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="eco-input pl-10"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="eco-btn-primary w-full py-3 mt-2">
              <span>{submitting ? "Signing in..." : "Sign In as Student"}</span>
              {!submitting && <ArrowRight className="h-4 w-4" />}
            </button>
          </form>

          <div className="rounded-xl bg-sage/55 border border-sage-border p-3.5 text-xs text-sage-muted">
            Student accounts are created by your institution&apos;s College Admin to verify campus affiliation.
          </div>

          <div className="pt-2 border-t border-sage-border flex items-center justify-between text-xs">
            <span className="text-sage-muted">College Administrator?</span>
            <Link
              to="/college/login"
              className="inline-flex items-center gap-1.5 font-semibold text-forest hover:underline"
            >
              <Building2 className="h-3.5 w-3.5" />
              Go to College Admin Login
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
