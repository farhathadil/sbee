import { useState } from "react";
import api from "../lib/api";

export default function LoginPage({ onLogin }) {
  const [form, setForm] = useState({ username: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      const { data } = await api.post("/api/auth/login", {
        username: form.username.trim(),
        password: form.password,
      });
      onLogin(data);
    } catch (err) {
      setError(err?.response?.data?.detail || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-shell">
      <section className="login-card">
        <p className="eyebrow">Secure sign-in</p>
        <h2>Log in to Spelling Bee Practice</h2>
        <p className="muted">Built-in accounts are ready for one admin and two students.</p>
        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            Username
            <input
              autoComplete="username"
              value={form.username}
              onChange={(event) => setForm((current) => ({ ...current, username: event.target.value }))}
              placeholder="admin, user1, or user2"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              value={form.password}
              onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))}
              placeholder="Enter password"
            />
          </label>
          {error && <p className="error">{error}</p>}
          <button disabled={busy || !form.username.trim() || !form.password} type="submit">
            {busy ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <div className="login-hint">
          <strong>Default passwords</strong>
          <span>`admin` uses `admin123`</span>
          <span>`user1` and `user2` use `user123`</span>
        </div>
      </section>
    </div>
  );
}
