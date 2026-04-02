import { useEffect, useMemo, useState } from "react";
import api from "../lib/api";

const DEFAULT_CONFIG = {
  student_name: "",
  mode: "mixed",
  difficulty: "any",
  count: 10,
  timed_seconds: 120,
  weak_only: false,
};

export default function StudentPage() {
  const [config, setConfig] = useState(DEFAULT_CONFIG);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [loading, setLoading] = useState(false);
  const [timer, setTimer] = useState(null);
  const [result, setResult] = useState(null);
  const [progress, setProgress] = useState(null);
  const [startedAt, setStartedAt] = useState(null);
  const [error, setError] = useState("");

  const quizActive = questions.length > 0 && !result;

  useEffect(() => {
    if (!quizActive || !timer || timer <= 0) {
      return;
    }
    const id = setInterval(() => setTimer((prev) => (prev ? prev - 1 : 0)), 1000);
    return () => clearInterval(id);
  }, [quizActive, timer]);

  useEffect(() => {
    if (quizActive && timer === 0) {
      handleSubmit();
    }
  }, [timer]);

  const answeredCount = useMemo(() => Object.values(answers).filter((v) => (v || "").trim() !== "").length, [answers]);

  async function loadProgress(student) {
    if (!student) return;
    try {
      const { data } = await api.get(`/api/students/${encodeURIComponent(student)}/progress`);
      setProgress(data);
    } catch {
      setProgress(null);
    }
  }

  async function startQuiz() {
    setError("");
    setLoading(true);
    setResult(null);
    try {
      const payload = {
        ...config,
        count: Number(config.count),
        timed_seconds: Number(config.timed_seconds) || null,
      };
      const { data } = await api.post("/api/quiz/generate", payload);
      setQuestions(data.questions);
      setAnswers({});
      setTimer(data.timed_seconds || null);
      setStartedAt(Date.now());
      await loadProgress(config.student_name);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to start quiz");
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit() {
    if (!questions.length) return;
    setLoading(true);
    setError("");
    try {
      const duration_seconds = startedAt ? Math.round((Date.now() - startedAt) / 1000) : 0;
      const payload = {
        student_name: config.student_name,
        mode: config.mode,
        difficulty: config.difficulty,
        timed_seconds: config.timed_seconds ? Number(config.timed_seconds) : null,
        duration_seconds,
        answers: questions.map((q) => ({
          word_id: q.word_id,
          exercise_type: q.exercise_type,
          prompt: q.prompt,
          user_answer: answers[q.index] || "",
        })),
      };
      const { data } = await api.post("/api/quiz/submit", payload);
      setResult(data);
      await loadProgress(config.student_name);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to submit quiz");
    } finally {
      setLoading(false);
    }
  }

  function updateAnswer(index, value) {
    setAnswers((prev) => ({ ...prev, [index]: value }));
  }

  return (
    <div className="page-grid">
      <section className="panel">
        <h2>Quiz Setup</h2>
        <div className="field-grid">
          <label>
            Student Name
            <input value={config.student_name} onChange={(e) => setConfig({ ...config, student_name: e.target.value })} />
          </label>
          <label>
            Mode
            <select value={config.mode} onChange={(e) => setConfig({ ...config, mode: e.target.value })}>
              <option value="match">Match Meaning</option>
              <option value="jumbled">Jumbled Word</option>
              <option value="missing">Missing Letters</option>
              <option value="meaning">Write Meaning</option>
              <option value="mixed">Random Mixed</option>
            </select>
          </label>
          <label>
            Difficulty
            <select value={config.difficulty} onChange={(e) => setConfig({ ...config, difficulty: e.target.value })}>
              <option value="any">Any</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </label>
          <label>
            Questions
            <input type="number" min="1" max="50" value={config.count} onChange={(e) => setConfig({ ...config, count: e.target.value })} />
          </label>
          <label>
            Timed Test (seconds)
            <input type="number" min="10" max="3600" value={config.timed_seconds} onChange={(e) => setConfig({ ...config, timed_seconds: e.target.value })} />
          </label>
          <label className="checkbox">
            <input type="checkbox" checked={config.weak_only} onChange={(e) => setConfig({ ...config, weak_only: e.target.checked })} />
            Weak Word Review Only
          </label>
        </div>
        <button disabled={loading || !config.student_name.trim()} onClick={startQuiz}>Start Quiz</button>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="panel">
        <h2>Quiz</h2>
        {quizActive && (
          <p className="muted">
            Answered {answeredCount}/{questions.length} {timer !== null && `| Time Left: ${timer}s`}
          </p>
        )}
        {questions.map((q) => (
          <div key={q.index} className="question">
            <p>
              <strong>Q{q.index}.</strong> {q.prompt}
            </p>
            {q.exercise_type === "match" ? (
              <select value={answers[q.index] || ""} onChange={(e) => updateAnswer(q.index, e.target.value)}>
                <option value="">Select meaning</option>
                {q.options.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            ) : (
              <input
                value={answers[q.index] || ""}
                onChange={(e) => updateAnswer(q.index, e.target.value)}
                placeholder={q.answer_hint || "Type your answer"}
              />
            )}
          </div>
        ))}

        {questions.length > 0 && !result && (
          <button disabled={loading} onClick={handleSubmit}>Submit Quiz</button>
        )}

        {result && (
          <div className="result">
            <h3>Score: {result.score_percent}%</h3>
            <p>{result.correct_answers} correct out of {result.total_questions}</p>
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Progress & History</h2>
        {!progress && <p className="muted">Start a quiz to load progress.</p>}
        {progress && (
          <>
            <p>Total Attempts: <strong>{progress.attempts}</strong></p>
            <p>Overall Accuracy: <strong>{progress.overall_accuracy}%</strong></p>
            <h3>Weak Words</h3>
            {progress.weak_words.length === 0 && <p className="muted">No weak words yet.</p>}
            {progress.weak_words.map((w) => (
              <p key={w.word_id}>Word #{w.word_id}: {Math.round(w.accuracy * 100)}% ({w.correct}/{w.attempts})</p>
            ))}
            <h3>Recent Attempts</h3>
            {progress.history.length === 0 && <p className="muted">No attempts yet.</p>}
            {progress.history.map((h) => (
              <p key={h.attempt_id}>#{h.attempt_id} | {h.mode}/{h.difficulty} | {h.score_percent}%</p>
            ))}
          </>
        )}
      </section>
    </div>
  );
}
