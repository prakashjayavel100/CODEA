import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Leaf,
  Lock,
  ShieldCheck,
} from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { authApi, extractErrorMessage } from "../services/api";

function getPasswordStrength(pw) {
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (/[A-Za-z]/.test(pw)) score += 1;
  if (/\d/.test(pw)) score += 1;
  if (/[^A-Za-z0-9]/.test(pw) || pw.length >= 12) score += 1;
  if (score <= 1) return { label: "Weak", color: "bg-red-500", width: "25%" };
  if (score === 2) return { label: "Fair", color: "bg-amber-500", width: "50%" };
  if (score === 3) return { label: "Good", color: "bg-leaf", width: "75%" };
  return { label: "Strong", color: "bg-forest", width: "100%" };
}

export default function ActivateAccount() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = (searchParams.get("token") || "").trim();

  const [validating, setValidating] = useState(true);
  const [validation, setValidation] = useState(null);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    let active = true;
    async function validate() {
      if (!token) {
        if (active) {
          setValidation({
            valid: false,
            status: "invalid",
            message: "No invitation token was found in your link.",
          });
          setValidating(false);
        }
        return;
      }

      setValidating(true);
      try {
        const res = await authApi.validateInvitation(token);
        if (active) setValidation(res);
      } catch (err) {
        if (active) {
          setValidation({
            valid: false,
            status: "invalid",
            message: extractErrorMessage(err, "Could not validate this invitation link."),
          });
        }
      } finally {
        if (active) setValidating(false);
      }
    }
    validate();
    return () => {
      active = false;
    };
  }, [token]);

  const strength = useMemo(() => getPasswordStrength(password), [password]);
  const hasMinLen = password.length >= 8;
  const hasLetterAndDigit = /[A-Za-z]/.test(password) && /\d/.test(password);
  const passwordsMatch = Boolean(password) && password === confirmPassword;

  const handleActivate = async (e) => {
    e.preventDefault();
    setError("");
    if (!hasMinLen || !hasLetterAndDigit) {
      setError("Password must be at least 8 characters and include both letters and numbers.");
      return;
    }
    if (!passwordsMatch) {
      setError("Password and Confirm Password do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.activateAccount({
        token,
        password,
        confirm_password: confirmPassword,
      });
      setSuccessMsg(
        res.message ||
          "Your account has been activated successfully! You can now log in using your registered email address and password."
      );
      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 2000);
    } catch (err) {
      setError(extractErrorMessage(err, "Account activation failed. Please request a fresh invitation."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4 sm:p-6">
      <div className="w-full max-w-lg bg-white rounded-2xl border border-sage-border shadow-soft overflow-hidden">
        <div className="bg-forest px-6 py-6 text-white">
          <Link to="/" className="inline-flex items-center gap-2.5 text-white">
            <span className="h-9 w-9 rounded-xl bg-white/15 flex items-center justify-center">
              <Leaf className="h-5 w-5" />
            </span>
            <span className="font-display text-lg font-bold">Green Education Platform</span>
          </Link>
          <h1 className="font-display text-2xl font-bold mt-4">Activate Student Account</h1>
          <p className="text-sm text-white/85 mt-1">
            Set your personal password to complete your campus eco-portal onboarding.
          </p>
        </div>

        <div className="p-6 sm:p-8 space-y-5">
          {validating ? (
            <LoadingSpinner label="Validating your invitation link..." />
          ) : successMsg ? (
            <div className="space-y-4 text-center py-2">
              <div className="mx-auto h-14 w-14 rounded-full bg-sage text-forest flex items-center justify-center">
                <CheckCircle2 className="h-8 w-8" />
              </div>
              <h2 className="font-display text-xl font-bold text-ink">Account Activated!</h2>
              <p className="text-sm text-sage-muted">{successMsg}</p>
              <p className="text-xs text-forest font-medium">Redirecting you to Student Login...</p>
              <Link to="/login" className="eco-btn-primary inline-flex">
                Go to Student Login
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          ) : !validation?.valid ? (
            <div className="space-y-4">
              <div className="rounded-xl border border-red-200 bg-red-50 p-4 flex items-start gap-3 text-red-800">
                <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <p className="text-sm font-bold">
                    {validation?.status === "expired"
                      ? "Invitation Expired"
                      : validation?.status === "used"
                      ? "Invitation Already Used"
                      : "Invalid Invitation Link"}
                  </p>
                  <p className="text-xs leading-relaxed">{validation?.message}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <Link to="/login" className="eco-btn-primary text-xs">
                  Go to Student Login
                </Link>
                <Link to="/" className="text-xs font-semibold text-forest hover:underline">
                  Back to Home
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleActivate} className="space-y-4">
              <div className="rounded-xl bg-sage/50 border border-sage-border p-4 space-y-1">
                <div className="flex items-center gap-2 text-xs font-semibold text-forest">
                  <ShieldCheck className="h-4 w-4" />
                  Verified Student Invitation
                </div>
                <p className="text-base font-bold text-ink">
                  Welcome, {validation.full_name}!
                </p>
                <p className="text-xs text-sage-muted">
                  {validation.college_name} · {validation.email_masked}
                </p>
              </div>

              {error && (
                <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 flex items-start gap-2.5 text-red-700 text-xs">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{error}</span>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-ink mb-1.5">
                  New Password *
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="At least 8 characters with letters & numbers"
                    className="eco-input pl-10 pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-sage-muted hover:text-ink"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>

                {password && (
                  <div className="mt-2 space-y-1.5">
                    <div className="h-1.5 w-full rounded-full bg-sage overflow-hidden">
                      <div
                        className={`h-full transition-all duration-200 ${strength.color}`}
                        style={{ width: strength.width }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-sage-muted">
                        Strength: <strong className="text-ink">{strength.label}</strong>
                      </span>
                      <span className={hasMinLen && hasLetterAndDigit ? "text-forest font-semibold" : "text-amber-700"}>
                        {hasMinLen && hasLetterAndDigit
                          ? "Meets security requirements"
                          : "Use 8+ chars with letters & digits"}
                      </span>
                    </div>
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink mb-1.5">
                  Confirm Password *
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type={showConfirm ? "text" : "password"}
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter your new password"
                    className="eco-input pl-10 pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirm((s) => !s)}
                    aria-label={showConfirm ? "Hide confirm password" : "Show confirm password"}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-sage-muted hover:text-ink"
                  >
                    {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {confirmPassword && (
                  <p
                    className={`text-[11px] mt-1 font-medium ${
                      passwordsMatch ? "text-forest" : "text-red-700"
                    }`}
                  >
                    {passwordsMatch ? "Passwords match" : "Passwords do not match"}
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="eco-btn-primary w-full py-3"
              >
                {submitting ? "Creating Account..." : "Create My Account"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
