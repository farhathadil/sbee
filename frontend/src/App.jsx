import { Link, Navigate, Route, Routes } from "react-router-dom";
import StudentPage from "./pages/StudentPage";
import AdminPage from "./pages/AdminPage";

export default function App() {
  return (
    <div className="app-shell">
      <header className="topbar">
        <h1>Spelling Bee Practice</h1>
        <nav>
          <Link to="/student">Student</Link>
          <Link to="/admin">Admin</Link>
        </nav>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Navigate to="/student" replace />} />
          <Route path="/student" element={<StudentPage />} />
          <Route path="/admin" element={<AdminPage />} />
        </Routes>
      </main>
    </div>
  );
}
