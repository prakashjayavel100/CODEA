import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import ActivateAccount from "./pages/ActivateAccount";
import Badges from "./pages/Badges";
import CollegeDashboard from "./pages/CollegeDashboard";
import CollegeLeaderboard from "./pages/CollegeLeaderboard";
import CollegeLocation from "./pages/CollegeLocation";
import CollegeLogin from "./pages/CollegeLogin";
import CollegeProfile from "./pages/CollegeProfile";
import CollegeQuizAdmin from "./pages/CollegeQuizAdmin";
import CollegeSubmissions from "./pages/CollegeSubmissions";
import EcoActivities from "./pages/EcoActivities";
import History from "./pages/History";
import LandingPage from "./pages/LandingPage";
import Leaderboard from "./pages/Leaderboard";
import ManageStudents from "./pages/ManageStudents";
import Profile from "./pages/Profile";
import StudentDashboard from "./pages/StudentDashboard";
import StudentLogin from "./pages/StudentLogin";
import StudentMonitoring from "./pages/StudentMonitoring";
import StudentQuiz from "./pages/StudentQuiz";
import SubmitActivity from "./pages/SubmitActivity";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<StudentLogin />} />
          <Route path="/activate-account" element={<ActivateAccount />} />
          <Route path="/college/login" element={<CollegeLogin />} />

          {/* Student Protected Routes */}
          <Route element={<ProtectedRoute allowedRole="student" />}>
            <Route element={<AppLayout />}>
              <Route path="/dashboard" element={<StudentDashboard />} />
              <Route path="/activities" element={<EcoActivities />} />
              <Route path="/submit" element={<SubmitActivity />} />
              <Route path="/quiz" element={<StudentQuiz />} />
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
              <Route path="/college/monitoring" element={<StudentMonitoring />} />
              <Route path="/college/leaderboard" element={<CollegeLeaderboard />} />
              <Route path="/college/students" element={<ManageStudents />} />
              <Route path="/college/activities" element={<CollegeSubmissions mode="activities" />} />
              <Route path="/college/results" element={<CollegeSubmissions mode="results" />} />
              <Route path="/college/quiz" element={<CollegeQuizAdmin />} />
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
