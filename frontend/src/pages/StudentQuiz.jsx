import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  Award,
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  HelpCircle,
  Play,
  Send,
  Sparkles,
  Trophy,
  XCircle,
} from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import ProgressBar from "../components/common/ProgressBar";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, studentQuizApi } from "../services/api";

function formatClock(seconds) {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export default function StudentQuiz() {
  const { refreshProfile } = useAuth();

  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);

  // Active quiz session
  const [activeAttempt, setActiveAttempt] = useState(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState({});
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Quiz result / review screen
  const [reviewAttempt, setReviewAttempt] = useState(null);

  const loadOverview = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await studentQuizApi.getTodayOverview();
      setOverview(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load today's environmental quiz."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  // Live countdown timer when quiz is active
  useEffect(() => {
    if (!activeAttempt) return;
    const interval = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [activeAttempt]);

  const handleStartQuiz = async () => {
    setStarting(true);
    setError("");
    setReviewAttempt(null);
    setConfirmSubmit(false);
    try {
      const res = await studentQuizApi.startQuiz();
      setActiveAttempt(res);
      setAnswers({});
      setCurrentIdx(0);
      setSecondsLeft(res.time_limit_seconds || 300);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not start the quiz. Please try again."));
    } finally {
      setStarting(false);
    }
  };

  const handleSelectOption = (questionId, optionText) => {
    setAnswers((prev) => ({
      ...prev,
      [questionId]: optionText,
    }));
  };

  const handleSubmitQuiz = async () => {
    if (!activeAttempt) return;
    setSubmitting(true);
    setError("");
    try {
      const result = await studentQuizApi.submitQuiz(activeAttempt.attempt_id, answers);
      setActiveAttempt(null);
      setConfirmSubmit(false);
      setReviewAttempt(result);
      await Promise.all([loadOverview(), refreshProfile()]);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to submit quiz answers."));
    } finally {
      setSubmitting(false);
    }
  };

  const answeredCount = useMemo(() => {
    if (!activeAttempt?.questions) return 0;
    return activeAttempt.questions.filter((q) => Boolean(answers[q.question_id])).length;
  }, [activeAttempt, answers]);

  if (loading && !overview) {
    return <LoadingSpinner label="Preparing environmental quiz..." />;
  }

  // ---------------------------------------------------------------------------
  // 1. ACTIVE QUIZ TAKING VIEW
  // ---------------------------------------------------------------------------
  if (activeAttempt) {
    const questions = activeAttempt.questions || [];
    const currentQ = questions[currentIdx];
    const progressPercent = questions.length > 0 ? Math.round((answeredCount / questions.length) * 100) : 0;

    return (
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="eco-card p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <span className="eco-badge bg-sage text-forest mb-1.5">
              Day {activeAttempt.day_number} Topic Quiz
            </span>
            <h1 className="text-lg sm:text-xl font-bold text-charcoal">{activeAttempt.topic}</h1>
          </div>
          <div
            className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl font-bold text-sm border shrink-0 ${
              secondsLeft <= 45
                ? "bg-red-50 border-red-200 text-red-700"
                : "bg-sage/50 border-forest/30 text-forest"
            }`}
          >
            <Clock className="h-4 w-4" />
            {formatClock(secondsLeft)}
          </div>
        </div>

        {error && (
          <div className="eco-card p-4 border-red-200 bg-red-50 flex items-start gap-3 text-red-700">
            <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
            <p className="text-sm">{error}</p>
          </div>
        )}

        <div className="eco-card p-5 space-y-3">
          <div className="flex items-center justify-between text-xs font-semibold text-charcoal/75">
            <span>
              Answered {answeredCount} of {questions.length} questions
            </span>
            <span>{progressPercent}% completed</span>
          </div>
          <ProgressBar value={progressPercent} />
          <div className="flex flex-wrap gap-2 pt-1">
            {questions.map((q, idx) => {
              const isCurrent = idx === currentIdx;
              const isAnswered = Boolean(answers[q.question_id]);
              return (
                <button
                  key={q.question_id}
                  type="button"
                  onClick={() => setCurrentIdx(idx)}
                  className={`h-9 w-9 rounded-xl text-xs font-bold border transition-colors ${
                    isCurrent
                      ? "bg-forest text-white border-forest"
                      : isAnswered
                      ? "bg-sage text-forest border-forest/40"
                      : "bg-white text-charcoal/70 border-sage-dark/30 hover:bg-cream"
                  }`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </div>
        </div>

        {currentQ && (
          <div className="eco-card p-6 space-y-5">
            <div className="flex items-center justify-between text-xs font-semibold text-forest">
              <span>
                Question {currentIdx + 1} of {questions.length}
              </span>
              <span>Select 1 Answer</span>
            </div>

            <h2 className="text-lg font-bold text-charcoal leading-snug">{currentQ.question}</h2>

            <div className="space-y-3">
              {currentQ.options.map((opt, oIdx) => {
                const selected = answers[currentQ.question_id] === opt;
                const letter = String.fromCharCode(65 + oIdx);
                return (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => handleSelectOption(currentQ.question_id, opt)}
                    className={`w-full text-left p-4 rounded-xl border transition-colors flex items-start gap-3 ${
                      selected
                        ? "bg-sage/60 border-forest text-forest font-semibold shadow-sm"
                        : "bg-white border-sage-dark/30 text-charcoal hover:bg-cream"
                    }`}
                  >
                    <span
                      className={`h-7 w-7 rounded-lg text-xs font-bold flex items-center justify-center shrink-0 ${
                        selected ? "bg-forest text-white" : "bg-cream text-charcoal/75 border border-sage-dark/25"
                      }`}
                    >
                      {letter}
                    </span>
                    <span className="text-sm leading-relaxed pt-0.5">{opt}</span>
                  </button>
                );
              })}
            </div>

            <div className="pt-3 border-t border-sage-dark/15 flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                disabled={currentIdx === 0}
                onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-sage-dark/40 text-sm font-semibold text-charcoal disabled:opacity-40 hover:bg-cream transition-colors"
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </button>

              <div className="flex items-center gap-2.5">
                {currentIdx < questions.length - 1 && (
                  <button
                    type="button"
                    onClick={() => setCurrentIdx((i) => Math.min(questions.length - 1, i + 1))}
                    className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-leaf hover:bg-forest text-white text-sm font-semibold transition-colors"
                  >
                    Next
                    <ChevronRight className="h-4 w-4" />
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setConfirmSubmit(true)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-forest hover:bg-forest-dark text-white text-sm font-semibold transition-colors"
                >
                  <Send className="h-4 w-4" />
                  Finish &amp; Submit
                </button>
              </div>
            </div>
          </div>
        )}

        {confirmSubmit && (
          <div className="eco-card p-6 border-2 border-forest/40 bg-sage/35 space-y-4">
            <h3 className="text-base font-bold text-charcoal">Confirm Quiz Submission</h3>
            <p className="text-sm text-charcoal/80">
              You have answered <strong>{answeredCount}</strong> out of{" "}
              <strong>{questions.length}</strong> questions.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={submitting}
                onClick={handleSubmitQuiz}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-forest hover:bg-forest-dark disabled:opacity-60 text-white text-sm font-semibold transition-colors"
              >
                <CheckCircle2 className="h-4 w-4" />
                {submitting ? "Grading Quiz..." : "Yes, Submit Quiz"}
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => setConfirmSubmit(false)}
                className="px-4 py-2.5 rounded-xl border border-sage-dark/40 bg-white text-sm font-semibold text-charcoal hover:bg-cream"
              >
                Review Questions
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }

  // ---------------------------------------------------------------------------
  // 2. TODAY'S QUIZ LAUNCH & RESULTS VIEW (CURRENT DAY TOPIC ONLY)
  // ---------------------------------------------------------------------------
  return (
    <div className="space-y-6">
      {error && (
        <div className="eco-card p-4 border-red-200 bg-red-50 flex items-start gap-3 text-red-700">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <p className="text-sm">{error}</p>
        </div>
      )}

      {/* Results Breakdown immediately after submit or clicking View Answers */}
      {reviewAttempt && (
        <div className="eco-card p-6 space-y-5 border-2 border-forest/35">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-sage-dark/20 pb-4">
            <div>
              <span className="eco-badge bg-forest text-white mb-2">
                Day {reviewAttempt.day_number} Results
              </span>
              <h2 className="text-xl font-bold text-charcoal">{reviewAttempt.topic}</h2>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="px-4 py-2.5 rounded-xl bg-sage/50 text-forest text-center">
                <p className="text-[11px] font-semibold uppercase tracking-wide">Score</p>
                <p className="text-xl font-extrabold">
                  {reviewAttempt.score} / {reviewAttempt.total_questions} ({reviewAttempt.accuracy_percent}%)
                </p>
              </div>
              <div className="px-4 py-2.5 rounded-xl bg-forest text-white text-center">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-white/80">
                  Points Awarded
                </p>
                <p className="text-xl font-extrabold">+{reviewAttempt.earned_points} pts</p>
              </div>
            </div>
          </div>

          {reviewAttempt.updated_total_points !== null &&
            reviewAttempt.updated_total_points !== undefined && (
              <div className="rounded-xl bg-cream border border-sage-dark/25 px-4 py-3 flex flex-wrap items-center gap-6 text-sm">
                <span className="text-charcoal/80">
                  Total Points:{" "}
                  <strong className="text-forest">{reviewAttempt.updated_total_points} pts</strong>
                </span>
                <span className="text-charcoal/80">
                  Quiz Points:{" "}
                  <strong className="text-forest">{reviewAttempt.updated_quiz_points} pts</strong>
                </span>
                {reviewAttempt.updated_rank && (
                  <span className="text-charcoal/80">
                    Current Rank: <strong className="text-forest">#{reviewAttempt.updated_rank}</strong>
                  </span>
                )}
              </div>
            )}

          <div className="space-y-4">
            {(reviewAttempt.results || []).map((item, idx) => (
              <div
                key={item.question_id}
                className={`rounded-xl border p-4 space-y-2.5 ${
                  item.is_correct ? "border-forest/30 bg-sage/25" : "border-red-200 bg-red-50/40"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm font-bold text-charcoal">
                    Q{idx + 1}. {item.question}
                  </p>
                  {item.is_correct ? (
                    <span className="inline-flex items-center gap-1 text-xs font-bold text-forest shrink-0">
                      <CheckCircle2 className="h-4 w-4" /> Correct
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-bold text-red-700 shrink-0">
                      <XCircle className="h-4 w-4" /> Incorrect
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  {item.options.map((opt) => {
                    const isCor = opt === item.correct_answer;
                    const isSel = opt === item.selected_answer;
                    let cls = "bg-white border-sage-dark/20 text-charcoal/80";
                    if (isCor) cls = "bg-sage/60 border-forest text-forest font-semibold";
                    else if (isSel && !isCor) cls = "bg-red-100 border-red-300 text-red-800 font-semibold";

                    return (
                      <div key={opt} className={`px-3 py-2 rounded-lg border ${cls}`}>
                        {opt}
                        {isCor && " (Correct)"}
                        {isSel && !isCor && " (Your Choice)"}
                      </div>
                    );
                  })}
                </div>

                {item.explanation && (
                  <p className="text-xs text-charcoal/80 bg-white/80 rounded-lg px-3 py-2 border border-sage-dark/15">
                    {item.explanation}
                  </p>
                )}
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setReviewAttempt(null)}
              className="px-4 py-2 rounded-xl border border-sage-dark/35 text-sm font-semibold text-charcoal hover:bg-cream"
            >
              Close
            </button>
          </div>
        </div>
      )}

      {/* Selected Topic & Direct Quiz Launch */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="eco-card p-6 lg:col-span-8 flex flex-col justify-between space-y-5">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="eco-badge bg-sage text-forest">
                <BookOpen className="h-3.5 w-3.5" />
                Day {overview?.day_number || 1} Topic
              </span>
              <span className="text-xs font-semibold text-charcoal/65">
                {overview?.questions_per_attempt || 5} Questions ·{" "}
                {Math.round((overview?.time_limit_seconds || 300) / 60)} mins · Up to +
                {overview?.max_points || 30} pts
              </span>
            </div>

            <h1 className="text-2xl font-bold text-charcoal">{overview?.topic}</h1>
          </div>

          {!overview?.quiz_available ? (
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-sm text-amber-800">
              {overview?.unavailable_reason || "Today's quiz topic has not been published yet."}
            </div>
          ) : overview?.completed_today ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-3">
                <span className="inline-flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 text-forest font-bold px-4 py-2.5 text-sm">
                  <CheckCircle2 className="h-4.5 w-4.5" />
                  Completed for Today (Day {overview?.day_number})
                </span>
                {overview?.latest_today_attempt && (
                  <button
                    type="button"
                    onClick={() => setReviewAttempt(overview.latest_today_attempt)}
                    className="inline-flex items-center gap-2 rounded-xl border border-sage-dark/40 bg-white hover:bg-sage/30 text-forest font-semibold px-4 py-2.5 text-sm transition-colors"
                  >
                    <HelpCircle className="h-4 w-4" />
                    View Score ({overview.latest_today_attempt.score}/
                    {overview.latest_today_attempt.total_questions})
                  </button>
                )}
              </div>
              <p className="text-xs text-sage-muted">
                One quiz attempt is allowed per day. Come back when the next day&apos;s topic opens.
              </p>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={starting}
                onClick={handleStartQuiz}
                className="inline-flex items-center gap-2 rounded-xl bg-forest hover:bg-forest-dark disabled:opacity-60 text-white font-semibold px-6 py-3 text-sm transition-colors"
              >
                {starting ? (
                  <>
                    <Sparkles className="h-4 w-4 animate-spin" />
                    Generating Quiz...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Start Today&apos;s Quiz
                  </>
                )}
              </button>
            </div>
          )}
        </div>

        {/* Quiz Points Summary */}
        <div className="eco-card p-6 lg:col-span-4 flex flex-col justify-between space-y-4">
          <h2 className="text-base font-bold text-charcoal flex items-center gap-2">
            <Award className="h-5 w-5 text-forest" />
            Quiz Points
          </h2>
          <div className="grid grid-cols-3 gap-2.5">
            <div className="rounded-xl bg-sage/45 p-3 text-center">
              <p className="text-[11px] font-semibold text-forest/80">Quiz Pts</p>
              <p className="text-xl font-extrabold text-forest mt-0.5">
                {overview?.student_quiz_points || 0}
              </p>
            </div>
            <div className="rounded-xl bg-cream p-3 text-center border border-sage-dark/20">
              <p className="text-[11px] font-semibold text-charcoal/65">Done</p>
              <p className="text-xl font-extrabold text-charcoal mt-0.5">
                {overview?.student_completed_quizzes || 0}
              </p>
            </div>
            <div className="rounded-xl bg-cream p-3 text-center border border-sage-dark/20">
              <p className="text-[11px] font-semibold text-charcoal/65">Total Pts</p>
              <p className="text-xl font-extrabold text-charcoal mt-0.5">
                {overview?.student_total_points || 0}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Previous Quiz Attempts */}
      <div className="eco-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Trophy className="h-5 w-5 text-forest" />
          <h2 className="text-lg font-bold text-charcoal">Previous Quiz Attempts</h2>
        </div>

        {(overview?.previous_attempts || []).length === 0 ? (
          <div className="rounded-xl bg-cream p-5 text-center text-sm text-charcoal/70">
            No completed quizzes yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-charcoal/60 border-b border-sage-dark/20">
                <tr>
                  <th className="py-2.5 px-3 font-semibold">Topic</th>
                  <th className="py-2.5 px-3 font-semibold">Score</th>
                  <th className="py-2.5 px-3 font-semibold">Points</th>
                  <th className="py-2.5 px-3 font-semibold">Date</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Answers</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-sage-dark/10">
                {overview.previous_attempts.map((att) => (
                  <tr key={att.attempt_id} className="hover:bg-cream/60">
                    <td className="py-3 px-3">
                      <span className="font-bold text-forest mr-2">Day {att.day_number}</span>
                      <span className="text-charcoal">{att.topic}</span>
                    </td>
                    <td className="py-3 px-3 font-semibold text-charcoal">
                      {att.score}/{att.total_questions} ({att.accuracy_percent}%)
                    </td>
                    <td className="py-3 px-3 font-bold text-forest">+{att.earned_points} pts</td>
                    <td className="py-3 px-3 text-xs text-charcoal/65">
                      {att.submitted_at ? new Date(att.submitted_at).toLocaleString() : "—"}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => setReviewAttempt(att)}
                        className="px-3 py-1.5 rounded-lg border border-sage-dark/35 text-xs font-semibold text-forest hover:bg-sage/40 transition-colors"
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
