import axios from "axios";

const configuredBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "";

const isLocalhostHost =
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1");

const isLocalhostConfigured =
  configuredBase.includes("localhost:") || configuredBase.includes("127.0.0.1:");

// On desktop localhost, talk directly to the configured backend (e.g. http://localhost:8000).
// On mobile LAN / HTTPS tunnel when VITE_API_BASE_URL points to localhost, use relative "/api"
// so Vite proxies both uploads and centralized GridFS /api/media/* reads to FastAPI.
// On production (Vercel + Render), VITE_API_BASE_URL points directly to Render on all devices.
export const API_BASE_URL =
  typeof window !== "undefined" && !isLocalhostHost && isLocalhostConfigured
    ? ""
    : configuredBase || "";

export const TOKEN_STORAGE_KEY = "green_edu_token";
export const ROLE_STORAGE_KEY = "green_edu_role";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function resolveAssetUrl(url) {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  if (url.startsWith("/api/media/") || url.startsWith("/uploads/")) {
    const backendOrigin = API_BASE_URL || (isLocalhostHost ? configuredBase : "");
    return `${backendOrigin}${url}`;
  }
  return url;
}

export function extractErrorMessage(error, fallback = "Something went wrong. Please try again.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item?.msg || JSON.stringify(item)).join(" ");
  }
  if (error?.message) {
    return error.message;
  }
  return fallback;
}

export const authApi = {
  studentLogin: (payload) => api.post("/api/auth/student/login", payload).then((r) => r.data),
  collegeLogin: (payload) => api.post("/api/auth/college/login", payload).then((r) => r.data),
  me: () => api.get("/api/auth/me").then((r) => r.data),
  validateInvitation: (token) =>
    api.get("/api/auth/validate-invitation", { params: { token } }).then((r) => r.data),
  activateAccount: (payload) =>
    api.post("/api/auth/activate-account", payload).then((r) => r.data),
};

export const collegeApi = {
  listPublic: () => api.get("/api/colleges").then((r) => r.data),
  getMe: () => api.get("/api/colleges/me").then((r) => r.data),
  updateMe: (payload) => api.put("/api/colleges/me", payload).then((r) => r.data),
  uploadAvatar: (formData) =>
    api
      .post("/api/colleges/me/avatar", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),
  getLocation: () => api.get("/api/colleges/me/location").then((r) => r.data),
  updateLocation: (payload) => api.put("/api/colleges/me/location", payload).then((r) => r.data),
  getDashboard: () => api.get("/api/college/dashboard").then((r) => r.data),
  listStudents: (params = {}) => api.get("/api/college/students", { params }).then((r) => r.data),
  createStudent: (payload) => api.post("/api/college/students", payload).then((r) => r.data),
  inviteStudent: (payload) => api.post("/api/admin/students/invite", payload).then((r) => r.data),
  resendInvitation: (studentId) =>
    api.post(`/api/admin/students/${studentId}/resend-invitation`).then((r) => r.data),
  listInvitations: () => api.get("/api/admin/students/invitations").then((r) => r.data),
  getStudentDetail: (id) => api.get(`/api/college/students/${id}`).then((r) => r.data),
  updateStudent: (id, payload) => api.put(`/api/college/students/${id}`, payload).then((r) => r.data),
  deleteStudent: (id, hardDelete = false) =>
    api.delete(`/api/college/students/${id}`, { params: { hard_delete: hardDelete } }).then((r) => r.data),
  listSubmissions: (params = {}) => api.get("/api/college/submissions", { params }).then((r) => r.data),
  getSubmissionDetail: (id) => api.get(`/api/college/submissions/${id}`).then((r) => r.data),
  deleteSubmission: (id) => api.delete(`/api/college/submissions/${id}`).then((r) => r.data),
  getLeaderboard: (includeDemo = true) =>
    api.get("/api/college/leaderboard", { params: { include_demo: includeDemo } }).then((r) => r.data),
};

export const studentApi = {
  getProfile: () => api.get("/api/students/me").then((r) => r.data),
  updateProfile: (payload) => api.put("/api/students/me", payload).then((r) => r.data),
  uploadAvatar: (formData) =>
    api
      .post("/api/students/me/avatar", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),
  getDashboard: () => api.get("/api/dashboard/me").then((r) => r.data),
  listActivities: () => api.get("/api/activities").then((r) => r.data),
  getActivityById: (id) => api.get(`/api/activities/${id}`).then((r) => r.data),
  submitGpsActivity: (formData) =>
    api
      .post("/api/submissions", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),
  retrySubmission: (id) => api.post(`/api/submissions/${id}/retry`).then((r) => r.data),
  listMySubmissions: (statusFilter) => {
    const params = {};
    if (statusFilter && statusFilter !== "All") {
      params.status = statusFilter;
    }
    return api.get("/api/submissions/me", { params }).then((r) => r.data);
  },
  getSubmissionById: (id) => api.get(`/api/submissions/${id}`).then((r) => r.data),
  getLeaderboard: (scope = "college", includeDemo = true) =>
    api.get("/api/leaderboard", { params: { scope, include_demo: includeDemo } }).then((r) => r.data),
  listAllBadges: () => api.get("/api/badges").then((r) => r.data),
  getMyBadges: () => api.get("/api/badges/me").then((r) => r.data),
  getMyStreak: () => api.get("/api/streaks/me").then((r) => r.data),
  getStreakCalendar: (month = null) =>
    api.get("/api/streaks/calendar", { params: month ? { month } : {} }).then((r) => r.data),
  getNextBadge: () => api.get("/api/streaks/next-badge").then((r) => r.data),
  acquireBeforeLock: (payload) => api.post("/api/location-locks/before", payload).then((r) => r.data),
  getActiveLocks: () => api.get("/api/location-locks/active").then((r) => r.data),
  releaseBeforeLock: () => api.delete("/api/location-locks/me").then((r) => r.data),
};

export const collegeQuizApi = {
  listDocuments: () => api.get("/api/college/quiz/documents").then((r) => r.data),
  uploadDocument: (formData) =>
    api
      .post("/api/college/quiz/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data),
  fetchPdfPreviewBlob: (docId, version) =>
    api
      .get(`/api/college/quiz/documents/${docId}/versions/${version}/preview`, {
        responseType: "blob",
      })
      .then((r) => r.data),
  getSchedule: () => api.get("/api/college/quiz/schedule").then((r) => r.data),
  updateSchedule: (activeDay) =>
    api.put("/api/college/quiz/schedule", { active_day: activeDay }).then((r) => r.data),
  generateDayQuestions: (dayNumber, count = 10) =>
    api
      .post(`/api/college/quiz/days/${dayNumber}/generate`, null, { params: { count } })
      .then((r) => r.data),
  listDayQuestions: (dayNumber) =>
    api.get(`/api/college/quiz/days/${dayNumber}/questions`).then((r) => r.data),
};

export const studentQuizApi = {
  getTodayOverview: (dayNumber = null) =>
    api
      .get("/api/quiz/today", { params: dayNumber ? { day_number: dayNumber } : {} })
      .then((r) => r.data),
  startQuiz: (dayNumber = null) =>
    api.post("/api/quiz/start", dayNumber ? { day_number: dayNumber } : {}).then((r) => r.data),
  submitQuiz: (attemptId, answers) =>
    api.post(`/api/quiz/${attemptId}/submit`, { answers }).then((r) => r.data),
  listAttempts: () => api.get("/api/quiz/attempts/me").then((r) => r.data),
  getAttemptDetail: (attemptId) => api.get(`/api/quiz/attempts/${attemptId}`).then((r) => r.data),
};

export const adminMonitoringApi = {
  listStudents: (params = {}) => api.get("/api/admin/monitoring/students", { params }).then((r) => r.data),
  getStudentDetail: (id, params = {}) =>
    api.get(`/api/admin/monitoring/students/${id}`, { params }).then((r) => r.data),
  getStreakConfig: () => api.get("/api/admin/monitoring/streak-config").then((r) => r.data),
  updateStreakConfig: (payload) => api.put("/api/admin/monitoring/streak-config", payload).then((r) => r.data),
};

export default api;
