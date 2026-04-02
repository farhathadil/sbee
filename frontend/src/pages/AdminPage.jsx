import { useEffect, useState } from "react";
import api from "../lib/api";

export default function AdminPage() {
  const [dashboard, setDashboard] = useState(null);
  const [batches, setBatches] = useState([]);
  const [batchId, setBatchId] = useState("");
  const [items, setItems] = useState([]);
  const [words, setWords] = useState([]);
  const [error, setError] = useState("");
  const [newWord, setNewWord] = useState({ word: "", meaning: "", difficulty: "medium" });

  useEffect(() => {
    loadDashboard();
    loadBatches();
    loadWords();
  }, []);

  async function loadDashboard() {
    const { data } = await api.get("/api/admin/dashboard");
    setDashboard(data);
  }

  async function loadBatches() {
    const { data } = await api.get("/api/admin/imports");
    setBatches(data);
  }

  async function loadItems(id) {
    if (!id) return;
    const { data } = await api.get(`/api/admin/imports/${id}/items`);
    setItems(data);
  }

  async function loadWords() {
    const { data } = await api.get("/api/admin/words");
    setWords(data);
  }

  async function uploadPdf(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    const formData = new FormData();
    formData.append("file", file);
    try {
      const { data } = await api.post("/api/admin/imports/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setBatchId(String(data.batch_id));
      await loadBatches();
      await loadItems(data.batch_id);
      await loadDashboard();
    } catch (err) {
      setError(err?.response?.data?.detail || "Upload failed");
    }
  }

  async function saveItem(item) {
    await api.put(`/api/admin/import-items/${item.id}`, {
      parsed_word: item.parsed_word,
      parsed_meaning: item.parsed_meaning,
      status: item.status,
    });
  }

  async function commitBatch() {
    if (!batchId) return;
    await Promise.all(items.map((item) => saveItem(item)));
    await api.post(`/api/admin/imports/${batchId}/commit`);
    await loadWords();
    await loadItems(batchId);
    await loadDashboard();
  }

  async function createWord() {
    await api.post("/api/admin/words", newWord);
    setNewWord({ word: "", meaning: "", difficulty: "medium" });
    await loadWords();
    await loadDashboard();
  }

  async function updateWord(word) {
    await api.put(`/api/admin/words/${word.id}`, {
      word: word.word,
      meaning: word.meaning,
      difficulty: word.difficulty,
      is_active: word.is_active,
    });
    await loadWords();
    await loadDashboard();
  }

  function patchItem(id, key, value) {
    setItems((prev) => prev.map((it) => (it.id === id ? { ...it, [key]: value } : it)));
  }

  function patchWord(id, key, value) {
    setWords((prev) => prev.map((it) => (it.id === id ? { ...it, [key]: value } : it)));
  }

  return (
    <div className="page-grid">
      <section className="panel">
        <h2>Admin Dashboard</h2>
        {!dashboard && <p className="muted">Loading dashboard...</p>}
        {dashboard && (
          <>
            <p>Total Words: <strong>{dashboard.total_words}</strong></p>
            <p>Import Batches: <strong>{dashboard.total_import_batches}</strong></p>
            <p>Pending Review Lines: <strong>{dashboard.pending_items}</strong></p>
            <p>Quiz Attempts: <strong>{dashboard.total_attempts}</strong></p>
            <p>Average Score: <strong>{dashboard.average_score}%</strong></p>
          </>
        )}
      </section>
      <section className="panel">
        <h2>PDF Upload & Parsing</h2>
        <input type="file" accept="application/pdf" onChange={uploadPdf} />
        <label>
          Import Batch
          <select value={batchId} onChange={(e) => { setBatchId(e.target.value); loadItems(e.target.value); }}>
            <option value="">Select batch</option>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>#{b.id} {b.filename}</option>
            ))}
          </select>
        </label>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="panel full-width">
        <h2>Admin Review Screen</h2>
        <p className="muted">Review parser output, fix mistakes, then commit approved rows to the word bank.</p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Line</th>
                <th>Raw</th>
                <th>Word</th>
                <th>Meaning</th>
                <th>Conf.</th>
                <th>Status</th>
                <th>Save</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{item.line_no}</td>
                  <td>{item.raw_line}</td>
                  <td><input value={item.parsed_word || ""} onChange={(e) => patchItem(item.id, "parsed_word", e.target.value)} /></td>
                  <td><input value={item.parsed_meaning || ""} onChange={(e) => patchItem(item.id, "parsed_meaning", e.target.value)} /></td>
                  <td>{item.confidence.toFixed(2)}</td>
                  <td>
                    <select value={item.status} onChange={(e) => patchItem(item.id, "status", e.target.value)}>
                      <option value="pending">pending</option>
                      <option value="approved">approved</option>
                      <option value="rejected">rejected</option>
                    </select>
                  </td>
                  <td><button onClick={() => saveItem(item)}>Save</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <button onClick={commitBatch} disabled={!batchId}>Commit Approved Rows to Word Bank</button>
      </section>

      <section className="panel full-width">
        <h2>Word Management</h2>
        <div className="field-grid">
          <input placeholder="word" value={newWord.word} onChange={(e) => setNewWord({ ...newWord, word: e.target.value })} />
          <input placeholder="meaning" value={newWord.meaning} onChange={(e) => setNewWord({ ...newWord, meaning: e.target.value })} />
          <select value={newWord.difficulty} onChange={(e) => setNewWord({ ...newWord, difficulty: e.target.value })}>
            <option value="easy">easy</option>
            <option value="medium">medium</option>
            <option value="hard">hard</option>
          </select>
          <button onClick={createWord}>Add Word</button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Word</th>
                <th>Meaning</th>
                <th>Difficulty</th>
                <th>Active</th>
                <th>Update</th>
              </tr>
            </thead>
            <tbody>
              {words.map((w) => (
                <tr key={w.id}>
                  <td>{w.id}</td>
                  <td><input value={w.word} onChange={(e) => patchWord(w.id, "word", e.target.value)} /></td>
                  <td><input value={w.meaning} onChange={(e) => patchWord(w.id, "meaning", e.target.value)} /></td>
                  <td>
                    <select value={w.difficulty} onChange={(e) => patchWord(w.id, "difficulty", e.target.value)}>
                      <option value="easy">easy</option>
                      <option value="medium">medium</option>
                      <option value="hard">hard</option>
                    </select>
                  </td>
                  <td>
                    <input type="checkbox" checked={w.is_active} onChange={(e) => patchWord(w.id, "is_active", e.target.checked)} />
                  </td>
                  <td><button onClick={() => updateWord(w)}>Save</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
