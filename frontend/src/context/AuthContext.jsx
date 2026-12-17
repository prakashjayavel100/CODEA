import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authApi, ROLE_STORAGE_KEY, TOKEN_STORAGE_KEY } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [role, setRole] = useState(() => localStorage.getItem(ROLE_STORAGE_KEY));
  const [student, setStudent] = useState(null);
  const [college, setCollege] = useState(null);
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)));

  const clearSession = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(ROLE_STORAGE_KEY);
    setToken(null);
    setRole(null);
    setStudent(null);
    setCollege(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    const storedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!storedToken) {
      clearSession();
      setLoading(false);
      return null;
    }

    try {
      const me = await authApi.me();
      setRole(me.role);
      localStorage.setItem(ROLE_STORAGE_KEY, me.role);
      if (me.role === "college_admin") {
        setCollege(me.college);
        setStudent(null);
      } else {
        setStudent(me.student);
        setCollege(null);
      }
      return me;
    } catch (error) {
      if (error?.response?.status === 401 || error?.response?.status === 403) {
        clearSession();
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    if (token) {
      refreshProfile();
    } else {
      setLoading(false);
    }
  }, [token, refreshProfile]);

  const loginStudent = async (credentials) => {
    const data = await authApi.studentLogin(credentials);
    localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    localStorage.setItem(ROLE_STORAGE_KEY, "student");
    setToken(data.access_token);
    setRole("student");
    setStudent(data.student);
    setCollege(null);
    return data.student;
  };

  const loginCollege = async (credentials) => {
    const data = await authApi.collegeLogin(credentials);
    localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    localStorage.setItem(ROLE_STORAGE_KEY, "college_admin");
    setToken(data.access_token);
    setRole("college_admin");
    setCollege(data.college);
    setStudent(null);
    return data.college;
  };

  const logout = () => {
    clearSession();
  };

  const isAuthenticated = Boolean(token && ((role === "student" && student) || (role === "college_admin" && college)));

  return (
    <AuthContext.Provider
      value={{
        token,
        role,
        student,
        setStudent,
        college,
        setCollege,
        loading,
        isAuthenticated,
        loginStudent,
        loginCollege,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
