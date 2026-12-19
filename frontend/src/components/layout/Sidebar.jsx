import { NavLink, useNavigate } from "react-router-dom";
import {
  Award,
  BarChart3,
  BookOpen,
  Building2,
  Camera,
  ClipboardList,
  Eye,
  FileText,
  History,
  LayoutDashboard,
  Leaf,
  LogOut,
  MapPin,
  Sprout,
  Trophy,
  User,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import Avatar from "../common/Avatar";

const STUDENT_NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/activities", label: "Eco Activities", icon: Sprout },
  { to: "/submit", label: "Submit Activity", icon: Camera },
  { to: "/quiz", label: "Daily Quiz", icon: BookOpen },
  { to: "/leaderboard", label: "Leaderboard", icon: Trophy },
  { to: "/history", label: "My History", icon: History },
  { to: "/badges", label: "Badges & Points", icon: Award },
  { to: "/profile", label: "My Profile", icon: User },
];

const COLLEGE_NAV = [
  { to: "/college/dashboard", label: "Dashboard Overview", icon: LayoutDashboard },
  { to: "/college/monitoring", label: "Student Activity Monitoring", icon: Eye },
  { to: "/college/leaderboard", label: "Student Leaderboard", icon: Trophy },
  { to: "/college/students", label: "Manage Students", icon: Users },
  { to: "/college/activities", label: "All Student Activities", icon: ClipboardList },
  { to: "/college/results", label: "Activity Results", icon: BarChart3 },
  { to: "/college/quiz", label: "Quiz Content", icon: FileText },
  { to: "/college/location", label: "College Location Settings", icon: MapPin },
  { to: "/college/profile", label: "College Profile", icon: Building2 },
];

export default function Sidebar({ open, onClose }) {
  const { role, student, college, logout } = useAuth();
  const navigate = useNavigate();

  const isAdmin = role === "college_admin";
  const navItems = isAdmin ? COLLEGE_NAV : STUDENT_NAV;

  const handleLogout = () => {
    logout();
    onClose?.();
    navigate(isAdmin ? "/college/login" : "/login");
  };

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-ink/30 backdrop-blur-[1px] lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-72 max-w-[276px] bg-white border-r border-sage-border flex flex-col justify-between transition-transform duration-200 lg:static lg:h-screen lg:overflow-y-auto lg:shrink-0 lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div>
          <div className="flex items-center justify-between px-5 py-5 border-b border-sage-border">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-forest text-white flex items-center justify-center shadow-sm">
                <Leaf className="h-5 w-5" />
              </div>
              <div>
                <p className="font-display font-bold text-ink text-base leading-tight">
                  Green Education
                </p>
                <p className="text-[11px] font-medium text-sage-muted">
                  {isAdmin ? "College Admin Portal" : "Student Eco Portal"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-sage-muted hover:bg-sage lg:hidden"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {isAdmin && college && (
            <div className="mx-4 mt-4 rounded-xl bg-sage/60 border border-sage-border p-3 flex items-center gap-3">
              <Avatar
                name={college.admin_name || college.college_name}
                src={college.avatar_url}
                size="md"
              />
              <div className="min-w-0">
                <p className="text-[11px] font-semibold text-forest uppercase tracking-wide">
                  {college.college_code}
                </p>
                <p className="text-sm font-bold text-ink truncate">
                  {college.college_name}
                </p>
                <p className="text-xs text-sage-muted truncate">
                  Admin: {college.admin_name}
                </p>
              </div>
            </div>
          )}

          {!isAdmin && student && (
            <div className="mx-4 mt-4 rounded-xl bg-sage/60 border border-sage-border p-3 flex items-center gap-3">
              <Avatar name={student.full_name} src={student.avatar_url} size="md" />
              <div className="min-w-0">
                <p className="text-sm font-semibold text-ink truncate">
                  {student.full_name}
                </p>
                <p className="text-xs text-forest font-medium">
                  {student.total_points} pts · Rank #{student.rank || "-"}
                </p>
              </div>
            </div>
          )}

          <nav className="mt-4 px-3 space-y-1" aria-label="Main navigation">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-forest text-white shadow-sm"
                      : "text-ink/80 hover:bg-sage hover:text-forest"
                  }`
                }
              >
                <Icon className="h-4.5 w-4.5 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="p-3 border-t border-sage-border">
          <button
            type="button"
            onClick={handleLogout}
            className="w-full flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium text-red-700 hover:bg-red-50 transition-colors"
          >
            <LogOut className="h-4.5 w-4.5 shrink-0" />
            <span>Logout</span>
          </button>
        </div>
      </aside>
    </>
  );
}
