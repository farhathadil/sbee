import { useEffect, useMemo, useState } from "react";
import api from "../lib/api";

const DEFAULT_CONFIG = {
  mode: "mixed",
  timed_seconds: 120,
};

function normalizePrompt(question) {
  if (!["jumbled", "missing"].includes(question.exercise_type)) {
    return question;
  }

  const separator = ": ";
  const splitAt = question.prompt.indexOf(separator);
  if (splitAt === -1) {
    return question;
  }

  return {
    ...question,
    prompt: `${question.prompt.slice(0, splitAt + separator.length)}${question.prompt.slice(splitAt + separator.length).toLowerCase()}`,
  };
}

export default function StudentPage({ currentUser }) {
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
    if (!quizActive || timer === null || timer <= 0) {
      return;
    }

    const id = setInterval(() => {
      setTimer((previous) => (previous > 0 ? previous - 1 : 0));
    }, 1000);

    return () => clearInterval(id);
  }, [quizActive, timer]);

  useEffect(() => {
    if (quizActive && timer === 0) {
      handleSubmit();
    }
  }, [quizActive, timer]);

  const answeredCount = useMemo(
    () => Object.values(answers).filter((value) => (value || "").trim() !== "").length,
    [answers]
  );

  const accuracyTone = progress?.overall_accuracy ?? 0;
  const waitingForReview = Boolean(progress?.pending_review_step);

  useEffect(() => {
    loadProgress(currentUser.username);
  }, [currentUser.username]);

  async function loadProgress(studentName) {
    if (!studentName) {
      setProgress(null);
      return;
    }

    try {
      const { data } = await api.get(`/api/students/${encodeURIComponent(studentName)}/progress`);
      setProgress(data);
    } catch {
      setProgress(null);
    }
  }

  async function startQuiz() {
    setLoading(true);
    setError("");
    setResult(null);

    try {
      const payload = {
        ...config,
        student_name: currentUser.username,
        difficulty: "any",
        count: 20,
        timed_seconds: Number(config.timed_seconds) || null,
        weak_only: false,
      };
      const { data } = await api.post("/api/quiz/generate", payload);
      setQuestions(data.questions.map(normalizePrompt));
      setAnswers({});
      setTimer(data.timed_seconds ?? null);
      setStartedAt(Date.now());
      await loadProgress(currentUser.username);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to start quiz");
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit() {
    if (!questions.length) {
      return;
    }

    setLoading(true);
    setError("");

    try {
      const durationSeconds = startedAt ? Math.round((Date.now() - startedAt) / 1000) : 0;
      const payload = {
        student_name: currentUser.username,
        mode: config.mode,
        difficulty: "any",
        timed_seconds: config.timed_seconds ? Number(config.timed_seconds) : null,
        duration_seconds: durationSeconds,
        answers: questions.map((question) => ({
          word_id: question.word_id,
          exercise_type: question.exercise_type,
          prompt: question.prompt,
          user_answer: answers[question.index] || "",
        })),
      };
      const { data } = await api.post("/api/quiz/submit", payload);
      setResult({
        ...data,
        review: data.review.map((entry) => normalizePrompt(entry)),
      });
      await loadProgress(currentUser.username);
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to submit quiz");
    } finally {
      setLoading(false);
    }
  }

  function updateAnswer(index, value) {
    setAnswers((previous) => ({ ...previous, [index]: value }));
  }

  function resetSession() {
    setQuestions([]);
    setAnswers({});
    setResult(null);
    setTimer(null);
    setStartedAt(null);
    setError("");
  }

  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">Student practice arena</p>
          <h2>Train with mixed quizzes, timed tests, and focused weak-word review.</h2>
          <p className="muted">
            Choose one exercise type or mix them together across matching, jumbled spelling, missing letters, and meaning recall.
          </p>
        </div>
        <div className="hero-badge">
          <span>Current step</span>
          <strong>{progress ? `${progress.current_step}/${progress.total_steps}` : "Ready"}</strong>
        </div>
      </section>

      {error && (
        <section className="status-strip">
          <p className="error">{error}</p>
        </section>
      )}

      <div className="page-grid two-one">
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Quiz setup</p>
              <h3>Build a practice session</h3>
            </div>
          </div>
          <div className="field-grid">
            <div className="account-panel">
              <span className="eyebrow">Logged in student</span>
              <strong>{currentUser.username}</strong>
              <p className="muted">Quiz history and weak-word tracking are tied to this account.</p>
            </div>
            <div className="account-panel">
              <span className="eyebrow">Step plan</span>
              <strong>{progress ? `Step ${progress.current_step}` : "Step 1"}</strong>
              <p className="muted">
                {waitingForReview
                  ? `Step ${progress.pending_review_step} is waiting for admin review before the next step unlocks.`
                  : "Each step uses the next 20 words in order."}
              </p>
            </div>
            <label>
              Quiz mode
              <select value={config.mode} onChange={(event) => setConfig({ ...config, mode: event.target.value })}>
                <option value="match">Match words with meanings</option>
                <option value="jumbled">Rearrange jumbled words</option>
                <option value="missing">Fill in missing letters</option>
                <option value="meaning">Write the meaning</option>
                <option value="mixed">Random mixed quiz</option>
              </select>
            </label>
            <label>
              Timed test in seconds
              <input
                type="number"
                min="10"
                max="3600"
                value={config.timed_seconds}
                onChange={(event) => setConfig({ ...config, timed_seconds: event.target.value })}
              />
            </label>
          </div>
          <div className="inline-actions">
            <button disabled={loading || waitingForReview} onClick={startQuiz}>Start current step</button>
            <button className="secondary" disabled={loading} onClick={resetSession}>Reset</button>
          </div>
        </section>

        <section className="panel progress-card">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Snapshot</p>
              <h3>Current performance</h3>
            </div>
          </div>
          <div className="progress-ring" data-tone={accuracyTone >= 75 ? "strong" : accuracyTone >= 50 ? "steady" : "starter"}>
            <strong>{progress ? `${progress.overall_accuracy}%` : "--"}</strong>
            <span>overall accuracy</span>
          </div>
          <p className="muted">
            {progress
              ? `${progress.attempts} recorded attempts for ${progress.student_name}. ${progress.pending_review_step ? `Step ${progress.pending_review_step} is pending admin review.` : `Unlocked through step ${progress.unlocked_step}.`}`
              : "Start a quiz to begin tracking history and weak words."}
          </p>
        </section>
      </div>

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="eyebrow">Live quiz</p>
            <h3>Answer the current session</h3>
          </div>
          {quizActive && (
            <div className="quiz-summary">
              <span>{answeredCount}/{questions.length} answered</span>
              {timer !== null && <strong>{timer}s left</strong>}
            </div>
          )}
        </div>

        {!questions.length && <p className="muted">Generate a quiz to begin.</p>}

        <div className="question-grid">
          {questions.map((question) => (
            <article key={question.index} className="question-card">
              <div className="question-meta">
                <span>Q{question.index}</span>
                <strong>{question.exercise_type}</strong>
              </div>
              <p>{question.prompt}</p>
              {question.exercise_type === "match" ? (
                <select value={answers[question.index] || ""} onChange={(event) => updateAnswer(question.index, event.target.value)}>
                  <option value="">Select meaning</option>
                  {question.options.map((option) => (
                    <option key={option} value={option}>{option}</option>
                  ))}
                </select>
              ) : (
                <input
                  value={answers[question.index] || ""}
                  onChange={(event) => updateAnswer(question.index, event.target.value)}
                  placeholder={question.answer_hint || "Type your answer"}
                />
              )}
            </article>
          ))}
        </div>

        {questions.length > 0 && !result && (
          <div className="inline-actions">
            <button disabled={loading} onClick={handleSubmit}>Submit quiz</button>
          </div>
        )}
      </section>

      {result && (
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Results</p>
              <h3>Review what was right and what needs work</h3>
            </div>
            <div className="result-pill">
              <strong>{result.score_percent}%</strong>
              <span>Step {result.step_number}: {result.correct_answers}/{result.total_questions} correct</span>
            </div>
          </div>
          <p className="muted">This step is waiting for admin review before the next step unlocks.</p>
          <div className="review-grid">
            {result.review.map((entry, index) => (
              <article key={`${entry.word_id}-${index}`} className={`review-card ${entry.is_correct ? "correct" : "wrong"}`}>
                <strong>{entry.word}</strong>
                <p>{entry.prompt}</p>
                <p><span>Your answer:</span> {entry.user_answer || "No answer"}</p>
                <p><span>Correct answer:</span> {entry.correct_answer}</p>
              </article>
            ))}
          </div>
        </section>
      )}

      <div className="page-grid two-one">
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Weak-word review</p>
              <h3>Focus on the words that need another pass</h3>
            </div>
          </div>
          {!progress?.weak_words?.length && <p className="muted">No weak words yet. Keep practicing and this list will adapt.</p>}
          <div className="stack-list">
            {progress?.weak_words?.map((word) => (
              <div key={word.word_id} className="list-card">
                <strong>{word.word}</strong>
                <span>{word.meaning}</span>
                <span>{Math.round(word.accuracy * 100)}% accuracy across {word.attempts} tries</span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="eyebrow">Quiz history</p>
              <h3>Track score progress over time</h3>
            </div>
          </div>
          {!progress?.history?.length && <p className="muted">No recorded history yet.</p>}
          <div className="stack-list">
            {progress?.history?.map((attempt) => (
              <div key={attempt.attempt_id} className="list-card">
                <strong>{attempt.score_percent}% score</strong>
                <span>Step {attempt.step_number || "?"} / {attempt.mode}</span>
                <span>{attempt.correct_answers}/{attempt.total_questions} correct in {attempt.duration_seconds}s</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
