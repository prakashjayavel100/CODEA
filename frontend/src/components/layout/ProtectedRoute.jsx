import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import LoadingSpinner from "../common/LoadingSpinner";

export default function ProtectedRoute({ allowedRole }) {
  const { isAuthenticated, role, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center">
        <LoadingSpinner label="Verifying your session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to={allowedRole === "college_admin" ? "/college/login" : "/login"} replace />;
  }

  if (allowedRole && role !== allowedRole) {
    return <Navigate to={role === "college_admin" ? "/college/dashboard" : "/dashboard"} replace />;
  }

  return <Outlet />;
}
