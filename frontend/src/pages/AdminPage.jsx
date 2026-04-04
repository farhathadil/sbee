import { useEffect, useMemo, useState } from "react";
import api from "../lib/api";

const EMPTY_WORD = { word: "", meaning: "", difficulty: "medium" };

export default function AdminPage() {
  const [dashboard, setDashboard] = useState(null);
  const [stepReviews, setStepReviews] = useState([]);
  const [batches, setBatches] = useState([]);
  const [batchId, setBatchId] = useState("");
  const [items, setItems] = useState([]);
  const [itemFilter, setItemFilter] = useState("all");
  const [words, setWords] = useState([]);
  const [wordSearch, setWordSearch] = useState("");
  const [newWord, setNewWord] = useState(EMPTY_WORD);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    bootstrap();
  }, []);

  async function bootstrap() {
    await Promise.all([loadDashboard(), loadStepReviews(), loadBatches(), loadWords("")]);
  }

  async function loadDashboard() {
    const { data } = await api.get("/api/admin/dashboard");
    setDashboard(data);
  }

  async function loadBatches() {
    const { data } = await api.get("/api/admin/imports");
    setBatches(data);
  }

  async function loadStepReviews() {
    const { data } = await api.get("/api/admin/step-reviews?status=pending");
    setStepReviews(data);
  }

  async function loadItems(id) {
    if (!id) {
      setItems([]);
      return;
    }
    const { data } = await api.get(`/api/admin/imports/${id}/items`);
    setItems(data);
  }

  async function loadWords(search = "") {
    const query = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    const { data } = await api.get(`/api/admin/words${query}`);
    setWords(data);
  }

  async function uploadImport(event) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const { data } = await api.post("/api/admin/imports/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setBatchId(String(data.batch_id));
      setMessage(`Imported ${data.line_count} lines from ${data.filename}. Review and commit the approved rows.`);
      await Promise.all([loadBatches(), loadItems(data.batch_id), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Upload failed");
    } finally {
      event.target.value = "";
      setBusy(false);
    }
  }

  async function seedFromBundledCsv() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post("/api/admin/imports/seed-default");
      setBatchId(String(data.batch_id));
      setMessage(`Seeded review batch from ${data.filename}.`);
      await Promise.all([loadBatches(), loadItems(data.batch_id), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to load bundled CSV");
    } finally {
      setBusy(false);
    }
  }

  async function saveItem(item) {
    await api.put(`/api/admin/import-items/${item.id}`, {
      parsed_word: item.parsed_word,
      parsed_meaning: item.parsed_meaning,
      status: item.status,
    });
  }

  async function saveAllVisibleItems() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await Promise.all(filteredItems.map((item) => saveItem(item)));
      setMessage("Saved the current review edits.");
      await Promise.all([loadItems(batchId), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to save review changes");
    } finally {
      setBusy(false);
    }
  }

  async function commitBatch() {
    if (!batchId) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");
    try {
      await Promise.all(items.map((item) => saveItem(item)));
      const { data } = await api.post(`/api/admin/imports/${batchId}/commit`);
      setMessage(`Committed ${data.imported} approved rows into the word bank.`);
      await Promise.all([loadWords(wordSearch), loadItems(batchId), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to commit batch");
    } finally {
      setBusy(false);
    }
  }

  async function createWord() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api.post("/api/admin/words", newWord);
      setNewWord(EMPTY_WORD);
      setMessage("Added a new word to the bank.");
      await Promise.all([loadWords(wordSearch), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to add word");
    } finally {
      setBusy(false);
    }
  }

  async function updateWord(word) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api.put(`/api/admin/words/${word.id}`, {
        word: word.word,
        meaning: word.meaning,
        difficulty: word.difficulty,
        is_active: word.is_active,
      });
      setMessage(`Saved changes for "${word.word}".`);
      await Promise.all([loadWords(wordSearch), loadDashboard()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to update word");
    } finally {
      setBusy(false);
    }
  }

  async function completeStepReview(submissionId, studentName, stepNumber) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(`/api/admin/step-reviews/${submissionId}/complete`);
      setMessage(`Reviewed ${studentName} step ${stepNumber}. Next unlocked step: ${data.next_step}.`);
      await Promise.all([loadDashboard(), loadStepReviews()]);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to complete step review");
    } finally {
      setBusy(false);
    }
  }

  function patchItem(id, key, value) {
    setItems((prev) => prev.map((item) => (item.id === id ? { ...item, [key]: value } : item)));
  }

  function patchWord(id, key, value) {
    setWords((prev) => prev.map((word) => (word.id === id ? { ...word, [key]: value } : word)));
  }

  const filteredItems = useMemo(() => {
    if (itemFilter === "all") {
      return items;
    }
    return items.filter((item) => item.status === itemFilter);
  }, [items, itemFilter]);

  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">Admin control center</p>
          <h2>Review imports, tune the word bank, and watch quiz activity.</h2>
          <p className="muted">
            The bundled CSV can seed the database automatically on first boot, and you can also upload fresh CSV or PDF files for review.
          </p>
        </div>
        <div className="hero-actions">
          <button disabled={busy} onClick={seedFromBundledCsv}>Load Bundled CSV Review Batch</button>
        </div>
      </section>

      {(error || message) && (
        <section className="status-strip">
          {error && <p className="error">{error}</p>}
          {message && <p className="success">{message}</p>}
        </section>
      )}

      <section className="stats-grid">
        <article className="stat-card">
          <span>Words in bank</span>
          <strong>{dashboard?.total_words ?? "..."}</strong>
        </article>
        <article className="stat-card">
          <span>Import batches</span>
          <strong>{dashboard?.total_import_batches ?? "..."}</strong>
        </article>
        <article className="stat-card">
          <span>Pending review rows</span>
          <strong>{dashboard?.pending_items ?? "..."}</strong>
        </article>
        <article className="stat-card">
          <span>Quiz attempts</span>
          <strong>{dashboard?.total_attempts ?? "..."}</strong>
        </article>
        <article className="stat-card">
          <span>Pending step reviews</span>
          <strong>{dashboard?.pending_step_reviews ?? "..."}</strong>
        </article>
        <article className="stat-card">
          <span>Average score</span>
          <strong>{dashboard ? `${dashboard.average_score}%` : "..."}</strong>
        </article>
      </section>

      <div className="page-grid two-one">
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Imports</p>
              <h3>Upload CSV or PDF</h3>
            </div>
          </div>
          <div className="field-grid">
            <label>
              File upload
              <input type="file" accept=".csv,application/pdf" onChange={uploadImport} disabled={busy} />
            </label>
            <label>
              Review batch
              <select
                value={batchId}
                onChange={(event) => {
                  setBatchId(event.target.value);
                  loadItems(event.target.value);
                }}
              >
                <option value="">Select batch</option>
                {batches.map((batch) => (
                  <option key={batch.id} value={batch.id}>
                    #{batch.id} {batch.filename}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <p className="muted">CSV files are ideal for the supplied word list. PDF uploads are parsed into editable review rows.</p>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Step reviews</p>
              <h3>Approve completed student steps</h3>
            </div>
          </div>
          {!stepReviews.length && <p className="muted">No student steps are waiting for review.</p>}
          <div className="mini-list">
            {stepReviews.map((review) => (
              <div key={review.submission_id} className="mini-card review-queue-card">
                <strong>{review.student_name}</strong>
                <span>Step {review.step_number} / {review.mode}</span>
                <span>{review.correct_answers}/{review.total_questions} correct ({review.score_percent}%)</span>
                <button disabled={busy} onClick={() => completeStepReview(review.submission_id, review.student_name, review.step_number)}>
                  Mark Reviewed and Unlock Next Step
                </button>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Recent activity</p>
              <h3>Latest quiz attempts</h3>
            </div>
          </div>
          {!dashboard?.recent_attempts?.length && <p className="muted">No quiz attempts yet.</p>}
          <div className="mini-list">
            {dashboard?.recent_attempts?.map((attempt) => (
              <div key={attempt.id} className="mini-card">
                <strong>{attempt.student_name}</strong>
                <span>Step {attempt.step_number || "?"} / {attempt.mode}</span>
                <span>{attempt.score_percent}%</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">Review queue</p>
            <h3>Correct parser output before committing it</h3>
          </div>
          <div className="inline-actions">
            <select value={itemFilter} onChange={(event) => setItemFilter(event.target.value)}>
              <option value="all">All statuses</option>
              <option value="pending">Pending only</option>
              <option value="approved">Approved only</option>
              <option value="rejected">Rejected only</option>
            </select>
            <button disabled={!batchId || busy} onClick={saveAllVisibleItems}>Save Visible Rows</button>
            <button disabled={!batchId || busy} onClick={commitBatch}>Commit Approved Rows</button>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Line</th>
                <th>Raw text</th>
                <th>Parsed word</th>
                <th>Parsed meaning</th>
                <th>Confidence</th>
                <th>Status</th>
                <th>Save</th>
              </tr>
            </thead>
            <tbody>
              {filteredItems.map((item) => (
                <tr key={item.id}>
                  <td>{item.line_no}</td>
                  <td className="raw-cell">{item.raw_line}</td>
                  <td>
                    <input value={item.parsed_word || ""} onChange={(event) => patchItem(item.id, "parsed_word", event.target.value)} />
                  </td>
                  <td>
                    <textarea
                      rows="3"
                      value={item.parsed_meaning || ""}
                      onChange={(event) => patchItem(item.id, "parsed_meaning", event.target.value)}
                    />
                  </td>
                  <td>{item.confidence.toFixed(2)}</td>
                  <td>
                    <select value={item.status} onChange={(event) => patchItem(item.id, "status", event.target.value)}>
                      <option value="pending">pending</option>
                      <option value="approved">approved</option>
                      <option value="rejected">rejected</option>
                    </select>
                  </td>
                  <td>
                    <button disabled={busy} onClick={() => saveItem(item)}>Save</button>
                  </td>
                </tr>
              ))}
              {filteredItems.length === 0 && (
                <tr>
                  <td colSpan="7" className="empty-cell">Choose a batch to start reviewing import rows.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">Word bank</p>
            <h3>Create, search, and edit words</h3>
          </div>
          <div className="inline-actions">
            <input
              placeholder="Search words or meanings"
              value={wordSearch}
              onChange={(event) => setWordSearch(event.target.value)}
            />
            <button disabled={busy} onClick={() => loadWords(wordSearch)}>Search</button>
          </div>
        </div>

        <div className="field-grid four-up">
          <input placeholder="Word" value={newWord.word} onChange={(event) => setNewWord({ ...newWord, word: event.target.value })} />
          <input placeholder="Meaning" value={newWord.meaning} onChange={(event) => setNewWord({ ...newWord, meaning: event.target.value })} />
          <select value={newWord.difficulty} onChange={(event) => setNewWord({ ...newWord, difficulty: event.target.value })}>
            <option value="easy">easy</option>
            <option value="medium">medium</option>
            <option value="hard">hard</option>
          </select>
          <button disabled={busy} onClick={createWord}>Add Word</button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Word</th>
                <th>Meaning</th>
                <th>Difficulty</th>
                <th>Source</th>
                <th>Active</th>
                <th>Save</th>
              </tr>
            </thead>
            <tbody>
              {words.map((word) => (
                <tr key={word.id}>
                  <td>{word.id}</td>
                  <td>
                    <input value={word.word} onChange={(event) => patchWord(word.id, "word", event.target.value)} />
                  </td>
                  <td>
                    <textarea rows="3" value={word.meaning} onChange={(event) => patchWord(word.id, "meaning", event.target.value)} />
                  </td>
                  <td>
                    <select value={word.difficulty} onChange={(event) => patchWord(word.id, "difficulty", event.target.value)}>
                      <option value="easy">easy</option>
                      <option value="medium">medium</option>
                      <option value="hard">hard</option>
                    </select>
                  </td>
                  <td>{word.source_doc || "manual"}</td>
                  <td>
                    <input type="checkbox" checked={word.is_active} onChange={(event) => patchWord(word.id, "is_active", event.target.checked)} />
                  </td>
                  <td>
                    <button disabled={busy} onClick={() => updateWord(word)}>Save</button>
                  </td>
                </tr>
              ))}
              {words.length === 0 && (
                <tr>
                  <td colSpan="7" className="empty-cell">No words match the current filter.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
