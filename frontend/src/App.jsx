import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import Badges from "./pages/Badges";
import CollegeDashboard from "./pages/CollegeDashboard";
import CollegeLeaderboard from "./pages/CollegeLeaderboard";
import CollegeLocation from "./pages/CollegeLocation";
import CollegeLogin from "./pages/CollegeLogin";
import CollegeProfile from "./pages/CollegeProfile";
import CollegeSubmissions from "./pages/CollegeSubmissions";
import EcoActivities from "./pages/EcoActivities";
import History from "./pages/History";
import Leaderboard from "./pages/Leaderboard";
import ManageStudents from "./pages/ManageStudents";
import Profile from "./pages/Profile";
import StudentDashboard from "./pages/StudentDashboard";
import StudentLogin from "./pages/StudentLogin";
import SubmitActivity from "./pages/SubmitActivity";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<StudentLogin />} />
          <Route path="/college/login" element={<CollegeLogin />} />

          {/* Student Protected Routes */}
          <Route element={<ProtectedRoute allowedRole="student" />}>
            <Route element={<AppLayout />}>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<StudentDashboard />} />
              <Route path="/activities" element={<EcoActivities />} />
              <Route path="/submit" element={<SubmitActivity />} />
              <Route path="/leaderboard" element={<Leaderboard />} />
              <Route path="/history" element={<History />} />
              <Route path="/badges" element={<Badges />} />
              <Route path="/profile" element={<Profile />} />
            </Route>
          </Route>

          {/* College Admin Protected Routes */}
          <Route element={<ProtectedRoute allowedRole="college_admin" />}>
            <Route element={<AppLayout />}>
              <Route path="/college/dashboard" element={<CollegeDashboard />} />
              <Route path="/college/leaderboard" element={<CollegeLeaderboard />} />
              <Route path="/college/students" element={<ManageStudents />} />
              <Route path="/college/activities" element={<CollegeSubmissions mode="activities" />} />
              <Route path="/college/results" element={<CollegeSubmissions mode="results" />} />
              <Route path="/college/location" element={<CollegeLocation />} />
              <Route path="/college/profile" element={<CollegeProfile />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
