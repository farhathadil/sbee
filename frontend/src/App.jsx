import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import api, { getStoredToken, setStoredToken } from "./lib/api";
import StudentPage from "./pages/StudentPage";
import AdminPage from "./pages/AdminPage";
import LoginPage from "./pages/LoginPage";

const THEME_KEY = "sbee-theme";

export default function App() {
  const [currentUser, setCurrentUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [theme, setTheme] = useState(() => {
    const savedTheme = window.localStorage.getItem(THEME_KEY);
    if (savedTheme === "light" || savedTheme === "dark") {
      return savedTheme;
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    async function bootstrapAuth() {
      const token = getStoredToken();
      if (!token) {
        setAuthReady(true);
        return;
      }

      try {
        const { data } = await api.get("/api/auth/me");
        setCurrentUser(data);
      } catch {
        setStoredToken(null);
        setCurrentUser(null);
      } finally {
        setAuthReady(true);
      }
    }

    bootstrapAuth();
  }, []);

  function handleLogin(payload) {
    setStoredToken(payload.token);
    setCurrentUser(payload.user);
    setAuthReady(true);
  }

  function handleLogout() {
    setStoredToken(null);
    setCurrentUser(null);
  }

  if (!authReady) {
    return (
      <div className="login-shell">
        <section className="login-card">
          <h2>Loading...</h2>
        </section>
      </div>
    );
  }

  if (!currentUser) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <h1>Spelling Bee Practice</h1>
        <div className="topbar-actions">
          <nav>
            <Link to="/student">Student</Link>
            {currentUser.role === "admin" && <Link to="/admin">Admin</Link>}
          </nav>
          <div className="user-chip">
            <strong>{currentUser.username}</strong>
            <span>{currentUser.role}</span>
          </div>
          <label className="theme-switch" aria-label="Toggle dark mode">
            <input
              type="checkbox"
              checked={theme === "dark"}
              onChange={() => setTheme((currentTheme) => (currentTheme === "dark" ? "light" : "dark"))}
            />
            <span className="theme-switch-track">
              <span className="theme-switch-thumb" />
            </span>
            <span className="theme-switch-label">{theme === "dark" ? "Dark" : "Light"}</span>
          </label>
          <button className="secondary" onClick={handleLogout}>Log out</button>
        </div>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Navigate to="/student" replace />} />
          <Route path="/student" element={<StudentPage currentUser={currentUser} />} />
          <Route
            path="/admin"
            element={currentUser.role === "admin" ? <AdminPage currentUser={currentUser} /> : <Navigate to="/student" replace />}
          />
        </Routes>
      </main>
    </div>
  );
}
