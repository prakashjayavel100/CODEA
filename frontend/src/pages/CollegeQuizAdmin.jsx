import { useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Eye,
  FileText,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { collegeQuizApi, extractErrorMessage } from "../services/api";

export default function CollegeQuizAdmin() {
  const [documents, setDocuments] = useState([]);
  const [schedule, setSchedule] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // 1-month curriculum PDF upload state
  const [title, setTitle] = useState("Green Education 30-Day Curriculum");
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  // Question inspection modal (optional read-only view)
  const [inspectDay, setInspectDay] = useState(null);
  const [inspectQuestions, setInspectQuestions] = useState([]);
  const [loadingQuestions, setLoadingQuestions] = useState(false);

  // PDF Preview Modal
  const [previewMeta, setPreviewMeta] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    setError("");
    try {
      const [docsRes, schedRes] = await Promise.all([
        collegeQuizApi.listDocuments(),
        collegeQuizApi.getSchedule(),
      ]);
      setDocuments(docsRes || []);
      setSchedule(schedRes || null);
      if (docsRes?.[0]?.title) {
        setTitle(docsRes[0].title);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load quiz content."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const primaryDoc = documents[0] || null;
  const activeVersionObj =
    primaryDoc?.versions?.find((v) => v.is_active) || primaryDoc?.versions?.[0] || null;

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Please select a PDF file first.");
      return;
    }
    setUploading(true);
    setError("");
    setNotice("");
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      fd.append("title", title.trim() || "Green Education 30-Day Curriculum");
      fd.append("topic", primaryDoc?.topic || "Daily Environmental Learning & Action");
      if (primaryDoc?.id) {
        fd.append("target_document_id", primaryDoc.id);
      }
      const res = await collegeQuizApi.uploadDocument(fd);
      setNotice(
        `Uploaded "${res.title}" (v${res.active_version || res.latest_version}) — ${res.days_detected} daily topics active. Questions generate automatically for students each day.`
      );
      setSelectedFile(null);
      const fileInput = document.getElementById("quiz-pdf-file-input");
      if (fileInput) fileInput.value = "";
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, "PDF upload failed."));
      await loadAll();
    } finally {
      setUploading(false);
    }
  };

  const handleInspectQuestions = async (dayNumber) => {
    setInspectDay(dayNumber);
    setLoadingQuestions(true);
    try {
      const res = await collegeQuizApi.listDayQuestions(dayNumber);
      setInspectQuestions(res?.questions || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load questions."));
    } finally {
      setLoadingQuestions(false);
    }
  };

  const handlePreviewPdf = async (doc, versionObj) => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      setPreviewUrl("");
    }
    setPreviewMeta({ docTitle: doc.title, version: versionObj.version, filename: versionObj.filename });
    setPreviewLoading(true);
    try {
      const blob = await collegeQuizApi.fetchPdfPreviewBlob(doc.id, versionObj.version);
      setPreviewUrl(URL.createObjectURL(blob));
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load PDF preview."));
      setPreviewMeta(null);
    } finally {
      setPreviewLoading(false);
    }
  };

  const closePreview = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl("");
    setPreviewMeta(null);
  };

  if (loading && !schedule && documents.length === 0) {
    return <LoadingSpinner label="Loading quiz curriculum..." />;
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
            <BookOpen className="h-3.5 w-3.5" />
            Quiz Content Management
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-0.5">
            Monthly Curriculum PDF
          </h1>
        </div>

        <div className="flex items-center gap-2.5">
          {schedule?.document_version && (
            <span className="rounded-full bg-forest text-white px-3 py-1 text-xs font-bold">
              Auto Active: Day {schedule.active_day} · v{schedule.document_version}
            </span>
          )}
          <button type="button" onClick={loadAll} className="eco-btn-secondary text-xs">
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="eco-card p-3.5 border-red-200 bg-red-50 flex items-start gap-2.5 text-red-700 text-sm">
          <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="eco-card p-3.5 border-forest/30 bg-sage/50 flex items-start gap-2.5 text-forest text-sm font-medium">
          <CheckCircle2 className="h-4.5 w-4.5 shrink-0 mt-0.5" />
          <span>{notice}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Upload Monthly PDF Once */}
        <div className="eco-card p-5 lg:col-span-5 flex flex-col justify-between space-y-4">
          <form onSubmit={handleUploadSubmit} className="space-y-3.5">
            <div className="flex items-center gap-2">
              <Upload className="h-4.5 w-4.5 text-forest" />
              <h2 className="font-display text-base font-bold text-ink">
                {primaryDoc ? "Update 1-Month Curriculum PDF" : "Upload 1-Month Curriculum PDF"}
              </h2>
            </div>

            <p className="text-xs text-sage-muted">
              Upload once for the month. Topics advance Day 1 → Day 30 automatically each day and quiz questions auto-generate for students.
            </p>

            <div>
              <label htmlFor="quiz-doc-title" className="block text-xs font-semibold text-ink mb-1">
                Curriculum Title
              </label>
              <input
                id="quiz-doc-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
                className="eco-input"
              />
            </div>

            <div>
              <label htmlFor="quiz-pdf-file-input" className="block text-xs font-semibold text-ink mb-1">
                PDF File (.pdf)
              </label>
              <input
                id="quiz-pdf-file-input"
                type="file"
                accept="application/pdf,.pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="w-full rounded-xl border border-dashed border-forest/40 bg-cream px-3 py-2.5 text-xs text-ink file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-forest file:text-white"
              />
            </div>

            <button
              type="submit"
              disabled={uploading}
              className="eco-btn-primary w-full py-2.5 text-sm"
            >
              <Upload className="h-4 w-4" />
              <span>{uploading ? "Indexing PDF..." : "Upload & Activate PDF"}</span>
            </button>
          </form>

          {primaryDoc && activeVersionObj && (
            <div className="rounded-xl border border-sage-border bg-cream/70 p-3.5 flex items-center justify-between gap-3 text-xs">
              <div className="min-w-0">
                <p className="font-bold text-ink flex items-center gap-1.5 truncate">
                  <FileText className="h-3.5 w-3.5 text-forest shrink-0" />
                  {activeVersionObj.filename}
                </p>
                <p className="text-sage-muted mt-0.5">
                  Active v{activeVersionObj.version} · {activeVersionObj.days_detected} days indexed
                </p>
              </div>
              <button
                type="button"
                onClick={() => handlePreviewPdf(primaryDoc, activeVersionObj)}
                className="eco-btn-secondary text-xs shrink-0 py-1.5 px-3"
              >
                <Eye className="h-3.5 w-3.5" />
                Preview PDF
              </button>
            </div>
          )}
        </div>

        {/* Automatic 30-Day Schedule (Read-only overview with internal scroll) */}
        <div className="eco-card p-5 lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CalendarDays className="h-4.5 w-4.5 text-forest" />
              <h2 className="font-display text-base font-bold text-ink">
                Automatic 30-Day Quiz Schedule
              </h2>
            </div>
            <span className="rounded-full bg-sage px-2.5 py-0.5 text-[11px] font-bold text-forest">
              Auto-Generated Daily
            </span>
          </div>

          {!schedule || schedule.total_days === 0 ? (
            <div className="rounded-xl bg-cream border border-sage-border p-6 text-center text-sm text-sage-muted">
              No PDF uploaded yet. Upload your 30-day PDF once to enable automatic daily quizzes for all students.
            </div>
          ) : (
            <>
              <div className="rounded-xl bg-emerald-50/75 border border-emerald-200 px-4 py-3 flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-bold uppercase tracking-wide text-forest">
                    Today&apos;s Active Topic (Day {schedule.active_day})
                  </p>
                  <p className="text-sm font-bold text-ink truncate">{schedule.active_topic}</p>
                </div>
                <span className="text-xs font-semibold text-forest">
                  Advances automatically each day
                </span>
              </div>

              <div className="max-h-64 overflow-y-auto rounded-xl border border-sage-border divide-y divide-sage-border">
                {schedule.schedule_days.map((d) => {
                  const isActive = d.day_number === schedule.active_day;
                  return (
                    <div
                      key={d.day_number}
                      className={`px-3.5 py-2.5 flex items-center justify-between gap-3 text-sm ${
                        isActive ? "bg-sage/45" : "bg-white hover:bg-cream/60"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-forest text-xs">Day {d.day_number}</span>
                          {isActive && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-forest text-white">
                              Today
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-ink truncate mt-0.5">{d.topic}</p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0 text-xs">
                        <span className="px-2 py-0.5 rounded-md bg-cream border border-sage-border font-semibold text-forest">
                          {d.question_count > 0 ? `${d.question_count} MCQs` : "Auto on attend"}
                        </span>
                        {d.question_count > 0 && (
                          <button
                            type="button"
                            onClick={() => handleInspectQuestions(d.day_number)}
                            className="text-forest hover:underline font-semibold"
                          >
                            View
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Question Pool Modal */}
      {inspectDay !== null && (
        <div
          className="fixed inset-0 z-50 bg-ink/50 flex items-center justify-center p-4"
          onClick={() => setInspectDay(null)}
        >
          <div
            className="bg-white rounded-2xl w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden shadow-xl border border-sage-border"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-3.5 border-b border-sage-border flex items-center justify-between bg-cream">
              <h3 className="font-display font-bold text-ink text-base">
                Day {inspectDay} Auto-Generated Questions ({inspectQuestions.length} MCQs)
              </h3>
              <button
                type="button"
                onClick={() => setInspectDay(null)}
                className="p-1.5 rounded-lg hover:bg-sage text-ink"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto flex-1">
              {loadingQuestions ? (
                <LoadingSpinner label={`Loading Day ${inspectDay} questions...`} />
              ) : inspectQuestions.length === 0 ? (
                <p className="text-sm text-sage-muted text-center py-8">
                  Questions for Day {inspectDay} will be generated automatically when the first student attends Day {inspectDay}.
                </p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {inspectQuestions.map((q, idx) => (
                    <div
                      key={q.id}
                      className="rounded-xl border border-sage-border bg-cream/60 p-4 space-y-2"
                    >
                      <p className="text-xs font-bold text-forest">
                        Q{idx + 1} · Page {q.source_page}
                      </p>
                      <p className="text-sm font-semibold text-ink">{q.question}</p>
                      <ul className="space-y-1 text-xs">
                        {q.options.map((opt) => {
                          const isCorrect = opt === q.correct_answer;
                          return (
                            <li
                              key={opt}
                              className={`px-2.5 py-1.5 rounded-lg border ${
                                isCorrect
                                  ? "bg-sage/60 border-forest/40 font-semibold text-forest"
                                  : "bg-white border-sage-border text-ink"
                              }`}
                            >
                              {isCorrect ? "✓ " : "• "}
                              {opt}
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* PDF Preview Modal */}
      {previewMeta && (
        <div
          className="fixed inset-0 z-50 bg-ink/60 flex items-center justify-center p-4"
          onClick={closePreview}
        >
          <div
            className="bg-white rounded-2xl w-full max-w-5xl h-[85vh] flex flex-col overflow-hidden shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-3.5 border-b border-sage-border flex items-center justify-between bg-cream">
              <h3 className="font-bold text-ink text-sm">
                {previewMeta.docTitle} — v{previewMeta.version} ({previewMeta.filename})
              </h3>
              <button type="button" onClick={closePreview} className="p-1.5 rounded-lg hover:bg-sage text-ink">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 bg-cream/40">
              {previewLoading ? (
                <div className="h-full flex items-center justify-center">
                  <LoadingSpinner label="Loading PDF..." />
                </div>
              ) : previewUrl ? (
                <iframe title="PDF Preview" src={previewUrl} className="w-full h-full border-0" />
              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
