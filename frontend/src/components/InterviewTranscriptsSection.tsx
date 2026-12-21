import { useState, useRef } from 'react'
import {
  Mic,
  Plus,
  Trash2,
  Edit3,
  Eye,
  EyeOff,
  Sparkles,
  CheckCircle,
  AlertTriangle,
  Calendar,
  Clock,
  FileText,
  MessageSquare,
  Check,
  X,
  Layers,
  Upload,
} from 'lucide-react'
import { api } from '../utils/api'
import {
  INTERVIEW_TYPES,
  MAX_INTERVIEWS_PER_CANDIDATE,
  MIN_TRANSCRIPT_CHARS,
  MAX_TRANSCRIPT_CHARS,
} from '../utils/interviewConstants'

export interface InterviewRecord {
  id: number
  candidate_id: number
  campaign_id: number
  interview_type: string
  interview_date: string | null
  transcript: string
  status: string
  interview_analysis: any | null
  created_at: string
  updated_at: string
}

export interface InterviewOverallAssessment {
  total_rounds: number
  evaluated_rounds: number
  pending_rounds: number
  has_pending_rounds: boolean
  weighted_score: number | null
  lowest_round_score: number | null
  highest_round_score: number | null
  score_spread: number | null
  consistency: string | null
  technical_rating: number | null
  problem_solving_rating: number | null
  communication_rating: number | null
  role_fit_rating: number | null
  strengths: string[]
  areas_to_improve: string[]
  skills_demonstrated: string[]
  skills_not_demonstrated: string[]
  concerns: string[]
  round_breakdown: Array<{
    interview_id: number
    interview_type: string
    interview_date: string | null
    score: number | null
    weight: number
    technical_rating: number | null
    problem_solving_rating: number | null
    communication_rating: number | null
    role_fit_rating: number | null
  }>
  summary: string
}

export interface InterviewSummaryResponse {
  candidate_id: number
  campaign_id: number
  max_allowed: number
  total_count: number
  remaining_slots: number
  evaluated_count: number
  pending_count: number
  overall_assessment: InterviewOverallAssessment
}

interface InterviewTranscriptsSectionProps {
  interviews: InterviewRecord[]
  summary: InterviewSummaryResponse | null
  rubricApproved: boolean
  error: string | null
  onClearError: () => void
  onCreate: (payload: {
    interview_type: string
    interview_date: string | null
    transcript: string
  }) => Promise<boolean>
  onUpdate: (
    interviewId: number,
    payload: {
      interview_type: string
      interview_date: string | null
      transcript: string
    }
  ) => Promise<boolean>
  onDelete: (interviewId: number) => Promise<void>
  onAnalyze: (interviewId: number) => Promise<void>
  analyzingId: number | null
}

const SAMPLE_TRANSCRIPT = `Interviewer: Hi, thanks for joining today. Could you walk us through a challenging backend issue you resolved?

Candidate: On our distributed task queue handling millions of events daily, PostgreSQL CPU and query latency spiked past 2 seconds at peak traffic.

Interviewer: How did you diagnose and fix it?

Candidate: EXPLAIN ANALYZE revealed sequential scans on a 15M-row partitioned table missing a composite index on (status, created_at). Adding the index concurrently plus Redis caching for idempotency checks dropped p99 latency from 2,100ms to 42ms.

Interviewer: How would you redesign this for 10x traffic?

Candidate: I would decouple messaging from transactional storage by moving event ingestion onto Apache Kafka while keeping PostgreSQL strictly for authoritative job state.`

function formatTimestamp(iso: string) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export default function InterviewTranscriptsSection({
  interviews,
  summary,
  rubricApproved,
  error,
  onClearError,
  onCreate,
  onUpdate,
  onDelete,
  onAnalyze,
  analyzingId,
}: InterviewTranscriptsSectionProps) {
  const used = summary?.total_count ?? interviews.length
  const maxAllowed = summary?.max_allowed ?? MAX_INTERVIEWS_PER_CANDIDATE
  const remaining = Math.max(0, maxAllowed - used)
  const atLimit = used >= maxAllowed

  const [formOpen, setFormOpen] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [interviewType, setInterviewType] = useState<string>('Technical Round 1')
  const [interviewDate, setInterviewDate] = useState<string>(() =>
    new Date().toISOString().slice(0, 10)
  )
  const [transcript, setTranscript] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({})
  const [fullTextIds, setFullTextIds] = useState<Record<number, boolean>>({})
  const [importingDoc, setImportingDoc] = useState(false)
  const [importedDocNotice, setImportedDocNotice] = useState<string | null>(null)
  const docInputRef = useRef<HTMLInputElement | null>(null)

  // Synchronous double-submit guard against rapid repeated clicks
  const submitLockRef = useRef(false)
  const analyzeLockRef = useRef<number | null>(null)

  const openNewForm = () => {
    if (atLimit) return
    onClearError()
    setLocalError(null)
    setEditingId(null)
    setInterviewType('Technical Round 1')
    setInterviewDate(new Date().toISOString().slice(0, 10))
    setTranscript('')
    setImportedDocNotice(null)
    setFormOpen(true)
  }

  const openEditForm = (rec: InterviewRecord) => {
    onClearError()
    setLocalError(null)
    setEditingId(rec.id)
    setInterviewType(rec.interview_type || 'Other')
    setInterviewDate(rec.interview_date || '')
    setTranscript(rec.transcript)
    setImportedDocNotice(null)
    setFormOpen(true)
  }

  const handleImportDocFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setImportingDoc(true)
    setLocalError(null)
    setImportedDocNotice(null)
    onClearError()
    try {
      const res = await api.parseInterviewDocument(file)
      setTranscript(res.transcript || '')
      setImportedDocNotice(
        res.truncated
          ? `Imported ${res.filename} (${res.character_count.toLocaleString()} chars; trimmed from ${res.original_length.toLocaleString()} to fit the 50,000-character limit).`
          : `Imported ${res.filename} (${res.character_count.toLocaleString()} chars). Review and click Save.`
      )
    } catch (err: any) {
      setLocalError(err.message || 'Could not import transcript document.')
    } finally {
      setImportingDoc(false)
      if (docInputRef.current) docInputRef.current.value = ''
    }
  }

  const closeForm = () => {
    setFormOpen(false)
    setEditingId(null)
    setLocalError(null)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (submitLockRef.current || submitting) return

    const cleaned = transcript.trim()
    if (cleaned.length < MIN_TRANSCRIPT_CHARS) {
      setLocalError(`Transcript must be at least ${MIN_TRANSCRIPT_CHARS} characters long.`)
      return
    }
    if (cleaned.length > MAX_TRANSCRIPT_CHARS) {
      setLocalError(`Transcript cannot exceed ${MAX_TRANSCRIPT_CHARS.toLocaleString()} characters.`)
      return
    }
    if (editingId === null && atLimit) {
      setLocalError(`Maximum of ${maxAllowed} interview transcripts reached for this candidate.`)
      return
    }

    submitLockRef.current = true
    setSubmitting(true)
    setLocalError(null)
    onClearError()

    try {
      const payload = {
        interview_type: interviewType,
        interview_date: interviewDate || null,
        transcript: cleaned,
      }
      const ok =
        editingId !== null
          ? await onUpdate(editingId, payload)
          : await onCreate(payload)

      if (ok) {
        closeForm()
      }
    } finally {
      submitLockRef.current = false
      setSubmitting(false)
    }
  }

  const handleAnalyzeClick = async (interviewId: number) => {
    if (analyzeLockRef.current !== null || analyzingId !== null) return
    analyzeLockRef.current = interviewId
    try {
      await onAnalyze(interviewId)
      setExpandedIds((prev) => ({ ...prev, [interviewId]: true }))
    } finally {
      analyzeLockRef.current = null
    }
  }

  const toggleExpand = (id: number) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  const toggleFullText = (id: number) => {
    setFullTextIds((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  const overall = summary?.overall_assessment
  const evaluatedCount = summary?.evaluated_count ?? interviews.filter((i) => i.status === 'analyzed').length
  const pendingCount = summary?.pending_count ?? interviews.length - evaluatedCount
  const displayError = localError || error

  return (
    <div
      data-tour="interview-transcripts-panel"
      className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-5 text-left"
    >
      {/* Header + Quota Badges */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 pb-4 border-b border-gray-100 dark:border-zinc-900">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[9px] font-bold text-emerald-500 uppercase tracking-widest">
              Multi-Round Evidence
            </span>
            <span className="px-2 py-0.5 rounded-full bg-zinc-100 dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 text-[10px] font-bold font-mono text-zinc-700 dark:text-zinc-300">
              {used} / {maxAllowed} used
            </span>
            <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold ${
              remaining > 0
                ? 'bg-primary/10 border-primary/20 text-primary'
                : 'bg-amber-500/10 border-amber-500/20 text-amber-500'
            }`}>
              {remaining} remaining
            </span>
          </div>
          <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
            <Mic className="w-4 h-4 text-emerald-500" />
            Interview Transcripts & Round Evaluations
          </h3>
          <p className="text-xs text-zinc-400">
            Save up to {maxAllowed} rounds per candidate (50,000 chars each). Each round is evaluated independently without overwriting previous results.
          </p>
        </div>

        <button
          type="button"
          onClick={openNewForm}
          disabled={atLimit || formOpen}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold shadow-sm transition-all cursor-pointer self-start sm:self-auto whitespace-nowrap"
          title={atLimit ? `Maximum of ${maxAllowed} transcripts reached` : 'Add interview round'}
        >
          <Plus className="w-3.5 h-3.5" />
          {atLimit ? `Limit Reached (${maxAllowed}/${maxAllowed})` : 'Add Round'}
        </button>
      </div>

      {/* Status Counts Strip */}
      {interviews.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 font-bold">
            <CheckCircle className="w-3 h-3" /> {evaluatedCount} Evaluated
          </span>
          {pendingCount > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-500 font-bold">
              <AlertTriangle className="w-3 h-3" /> {pendingCount} Pending Evaluation
            </span>
          )}
        </div>
      )}

      {displayError && (
        <div className="p-3 bg-red-500/5 border border-red-500/15 rounded-xl text-red-500 text-xs font-medium">
          {displayError}
        </div>
      )}

      {/* Overall Multi-Round Assessment Summary */}
      {overall && overall.evaluated_rounds > 0 && (
        <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 space-y-3 text-xs">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <h4 className="font-display font-bold text-zinc-900 dark:text-white flex items-center gap-1.5 text-sm">
              <Layers className="w-4 h-4 text-primary" />
              Overall Multi-Round Interview Assessment
            </h4>
            <div className="flex flex-wrap items-center gap-1.5">
              {overall.consistency && (
                <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold border uppercase tracking-wider ${
                  overall.consistency === 'Divergent'
                    ? 'bg-red-500/10 border-red-500/20 text-red-500'
                    : overall.consistency === 'Mixed'
                    ? 'bg-amber-500/10 border-amber-500/20 text-amber-500'
                    : 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500'
                }`}>
                  {overall.consistency}
                </span>
              )}
              {overall.weighted_score !== null && (
                <span className="px-2.5 py-0.5 rounded-md bg-white dark:bg-zinc-950 border border-primary/30 text-primary font-mono font-bold text-xs">
                  Weighted: {overall.weighted_score}/100
                </span>
              )}
            </div>
          </div>

          <p className="text-[11px] text-zinc-700 dark:text-zinc-300 leading-relaxed">
            {overall.summary}
          </p>

          {overall.has_pending_rounds && (
            <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-600 dark:text-amber-400 text-[11px] font-semibold flex items-center gap-2">
              <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
              {overall.pending_rounds} interview round{overall.pending_rounds === 1 ? ' is' : 's are'} still pending evaluation and not yet included in this summary.
            </div>
          )}

          {/* Round-weighted competency ratings */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center">
            <div className="p-2 rounded-lg bg-white/80 dark:bg-zinc-950/70 border border-gray-150 dark:border-zinc-900">
              <span className="text-[9px] font-bold text-zinc-400 uppercase block">Range</span>
              <span className="font-mono font-bold text-xs text-zinc-900 dark:text-white">
                {overall.lowest_round_score ?? '--'}–{overall.highest_round_score ?? '--'}
              </span>
            </div>
            <div className="p-2 rounded-lg bg-white/80 dark:bg-zinc-950/70 border border-gray-150 dark:border-zinc-900">
              <span className="text-[9px] font-bold text-zinc-400 uppercase block">Technical</span>
              <span className="font-mono font-bold text-xs text-zinc-900 dark:text-white">
                {overall.technical_rating ?? '--'}/10
              </span>
            </div>
            <div className="p-2 rounded-lg bg-white/80 dark:bg-zinc-950/70 border border-gray-150 dark:border-zinc-900">
              <span className="text-[9px] font-bold text-zinc-400 uppercase block">Problem Solv</span>
              <span className="font-mono font-bold text-xs text-zinc-900 dark:text-white">
                {overall.problem_solving_rating ?? '--'}/10
              </span>
            </div>
            <div className="p-2 rounded-lg bg-white/80 dark:bg-zinc-950/70 border border-gray-150 dark:border-zinc-900">
              <span className="text-[9px] font-bold text-zinc-400 uppercase block">Comm</span>
              <span className="font-mono font-bold text-xs text-zinc-900 dark:text-white">
                {overall.communication_rating ?? '--'}/10
              </span>
            </div>
            <div className="p-2 rounded-lg bg-white/80 dark:bg-zinc-950/70 border border-gray-150 dark:border-zinc-900 col-span-2 sm:col-span-1">
              <span className="text-[9px] font-bold text-zinc-400 uppercase block">Role Fit</span>
              <span className="font-mono font-bold text-xs text-zinc-900 dark:text-white">
                {overall.role_fit_rating ?? '--'}/10
              </span>
            </div>
          </div>

          {overall.concerns?.length > 0 && (
            <div className="space-y-1">
              <span className="text-[10px] font-bold uppercase tracking-wider text-amber-500 block">
                Cross-Round Notes & Flags
              </span>
              <ul className="list-disc list-inside space-y-0.5 text-[11px] text-zinc-700 dark:text-zinc-300">
                {overall.concerns.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          {overall.skills_demonstrated?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {overall.skills_demonstrated.map((s, idx) => (
                <span
                  key={idx}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 text-[10px] font-bold"
                >
                  <Check className="w-3 h-3" /> {s}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Add / Edit Transcript Form */}
      {formOpen && (
        <form
          onSubmit={handleSubmit}
          className="rounded-xl border border-primary/30 bg-zinc-50 dark:bg-zinc-900/40 p-4 space-y-3.5 text-xs"
        >
          <div className="flex items-center justify-between">
            <h4 className="font-display font-bold text-zinc-900 dark:text-white text-sm">
              {editingId !== null ? 'Edit Interview Transcript' : 'Add New Interview Round'}
            </h4>
            <button
              type="button"
              onClick={closeForm}
              className="p-1 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 cursor-pointer"
              aria-label="Close transcript form"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">
                Interview Type
              </label>
              <select
                value={interviewType}
                onChange={(e) => setInterviewType(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-950 text-zinc-900 dark:text-white text-xs focus:outline-none"
              >
                {INTERVIEW_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">
                Interview Date
              </label>
              <input
                type="date"
                value={interviewDate}
                onChange={(e) => setInterviewDate(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-950 text-zinc-900 dark:text-white text-xs focus:outline-none"
              />
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between text-[10px]">
              <label className="font-bold text-zinc-400 uppercase tracking-wide">
                Transcript Content
              </label>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  ref={docInputRef}
                  type="file"
                  accept=".txt,.docx,.md,.vtt,.srt"
                  className="hidden"
                  onChange={handleImportDocFile}
                />
                <button
                  type="button"
                  onClick={() => docInputRef.current?.click()}
                  disabled={importingDoc}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/10 hover:bg-primary/15 border border-primary/20 text-primary font-bold cursor-pointer disabled:opacity-50"
                >
                  <Upload className="w-3 h-3" />
                  {importingDoc ? 'Importing...' : 'Import Doc (.txt/.docx/.vtt/.srt)'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setTranscript(SAMPLE_TRANSCRIPT)
                    setImportedDocNotice(null)
                  }}
                  className="text-primary font-bold hover:underline cursor-pointer"
                >
                  Load Sample
                </button>
                <span
                  className={`font-mono ${
                    transcript.length > MAX_TRANSCRIPT_CHARS
                      ? 'text-red-500 font-bold'
                      : transcript.trim().length >= MIN_TRANSCRIPT_CHARS
                      ? 'text-zinc-400'
                      : 'text-amber-500 font-bold'
                  }`}
                >
                  {transcript.length.toLocaleString()} / {MAX_TRANSCRIPT_CHARS.toLocaleString()} chars
                </span>
              </div>
            </div>
            {importedDocNotice && (
              <div className="p-2 rounded-lg bg-accent/10 border border-accent/20 text-accent text-[10px] font-medium">
                {importedDocNotice}
              </div>
            )}
            <textarea
              required
              rows={8}
              maxLength={MAX_TRANSCRIPT_CHARS}
              placeholder="Interviewer: ...&#10;Candidate: ..."
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              className="w-full px-3 py-2.5 rounded-lg border border-gray-200 dark:border-zinc-800 bg-white dark:bg-zinc-950 text-zinc-900 dark:text-white font-mono text-[11px] leading-relaxed focus:outline-none resize-y"
            />
            {editingId !== null && (
              <p className="text-[10px] text-zinc-400">
                Note: Updating transcript text resets this round’s evaluation to pending until re-analyzed. Updating only type or date keeps its evaluation intact.
              </p>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={closeForm}
              className="px-3.5 py-2 rounded-xl border border-gray-200 dark:border-zinc-700 text-xs font-semibold text-zinc-600 dark:text-zinc-300 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={
                submitting ||
                transcript.trim().length < MIN_TRANSCRIPT_CHARS ||
                transcript.length > MAX_TRANSCRIPT_CHARS
              }
              className="px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold shadow-sm cursor-pointer"
            >
              {submitting
                ? 'Saving...'
                : editingId !== null
                ? 'Save Changes'
                : 'Save Transcript'}
            </button>
          </div>
        </form>
      )}

      {/* Transcript Cards List */}
      {interviews.length === 0 ? (
        <div className="p-6 rounded-xl border border-dashed border-gray-200 dark:border-zinc-800 text-center space-y-2.5">
          <Mic className="w-8 h-8 text-zinc-400 mx-auto" />
          <p className="text-xs font-bold text-zinc-700 dark:text-zinc-300">
            No Interview Transcripts Yet
          </p>
          <p className="text-[11px] text-zinc-400 max-w-md mx-auto">
            Add up to {maxAllowed} rounds (HR Screening, Technical, System Design, Behavioural) to build a complete multi-round evaluation alongside assessment scores.
          </p>
          <button
            type="button"
            onClick={openNewForm}
            className="mt-1 text-xs font-bold text-primary hover:underline cursor-pointer"
          >
            + Add First Interview Round
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {interviews.map((rec) => {
            const isAnalyzed = rec.status === 'analyzed' && rec.interview_analysis
            const isExpanded = expandedIds[rec.id] ?? isAnalyzed
            const showFull = fullTextIds[rec.id] ?? false
            const isAnalyzingThis = analyzingId === rec.id
            const analysis = rec.interview_analysis
            const roundScore = analysis?.overall_interview_score ?? analysis?.interview_score

            return (
              <div
                key={rec.id}
                className="rounded-xl border border-gray-200/80 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-900/30 p-4 space-y-3 text-xs"
              >
                {/* Card Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded-lg bg-primary/10 border border-primary/20 text-primary text-[11px] font-bold">
                        {rec.interview_type || 'Other'}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider border ${
                          isAnalyzed
                            ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500'
                            : 'bg-amber-500/10 border-amber-500/20 text-amber-500'
                        }`}
                      >
                        {isAnalyzed ? (
                          <>
                            <CheckCircle className="w-3 h-3" /> Evaluated
                          </>
                        ) : (
                          <>
                            <AlertTriangle className="w-3 h-3" /> Pending Evaluation
                          </>
                        )}
                      </span>
                      {isAnalyzed && roundScore !== undefined && roundScore !== null && (
                        <span className="font-mono font-bold text-xs text-emerald-500">
                          {roundScore}/100
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] text-zinc-400">
                      {rec.interview_date && (
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="w-3 h-3" /> {rec.interview_date}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1">
                        <FileText className="w-3 h-3" /> {rec.transcript.length.toLocaleString()} chars
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" /> Added {formatTimestamp(rec.created_at)}
                      </span>
                      {rec.updated_at && rec.updated_at !== rec.created_at && (
                        <span>Updated {formatTimestamp(rec.updated_at)}</span>
                      )}
                    </div>
                  </div>

                  {/* Round Actions */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => toggleExpand(rec.id)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-gray-200 dark:border-zinc-700 bg-white dark:bg-zinc-950 text-zinc-600 dark:text-zinc-300 text-[11px] font-semibold hover:border-primary/30 cursor-pointer"
                    >
                      {isExpanded ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
                      {isExpanded ? 'Hide' : 'View'}
                    </button>

                    <button
                      type="button"
                      onClick={() => openEditForm(rec)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-gray-200 dark:border-zinc-700 bg-white dark:bg-zinc-950 text-zinc-600 dark:text-zinc-300 text-[11px] font-semibold hover:border-primary/30 cursor-pointer"
                    >
                      <Edit3 className="w-3 h-3" /> Edit
                    </button>

                    <button
                      type="button"
                      onClick={() => handleAnalyzeClick(rec.id)}
                      disabled={isAnalyzingThis || analyzingId !== null || !rubricApproved}
                      title={!rubricApproved ? 'Approve the campaign rubric first' : undefined}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-[11px] font-bold cursor-pointer"
                    >
                      <Sparkles className="w-3 h-3" />
                      {isAnalyzingThis
                        ? 'Evaluating...'
                        : isAnalyzed
                        ? 'Re-run'
                        : 'Evaluate Round'}
                    </button>

                    <button
                      type="button"
                      onClick={() => onDelete(rec.id)}
                      className="p-1.5 rounded-lg text-red-500 hover:bg-red-500/10 cursor-pointer"
                      aria-label={`Delete ${rec.interview_type} transcript`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Expanded Transcript & Individual Round Evaluation */}
                {isExpanded && (
                  <div className="space-y-4 pt-3 border-t border-gray-200/60 dark:border-zinc-800">
                    {/* Transcript text */}
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-zinc-700 dark:text-zinc-300 text-[11px]">
                          Transcript Content
                        </span>
                        {rec.transcript.length > 500 && (
                          <button
                            type="button"
                            onClick={() => toggleFullText(rec.id)}
                            className="text-[10px] font-bold text-primary hover:underline cursor-pointer"
                          >
                            {showFull ? 'Show Less' : 'Show Full Transcript'}
                          </button>
                        )}
                      </div>
                      <pre className="text-[11px] text-zinc-600 dark:text-zinc-300 font-mono whitespace-pre-wrap max-h-60 overflow-y-auto bg-white dark:bg-zinc-950 p-3 rounded-lg border border-gray-150 dark:border-zinc-800 leading-relaxed">
                        {showFull ? rec.transcript : rec.transcript.slice(0, 500)}
                        {!showFull && rec.transcript.length > 500 ? '...' : ''}
                      </pre>
                    </div>

                    {/* Individual Round Evaluation Result */}
                    {isAnalyzed ? (
                      <div className="space-y-3 bg-white dark:bg-zinc-950 p-4 rounded-xl border border-gray-150 dark:border-zinc-800">
                        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center">
                          <div className="p-2 bg-zinc-50 dark:bg-zinc-900/50 rounded-lg border border-gray-150 dark:border-zinc-800">
                            <span className="text-[9px] font-bold text-zinc-400 uppercase block">Score</span>
                            <span className="font-mono font-extrabold text-sm text-emerald-500">
                              {roundScore ?? '--'}/100
                            </span>
                          </div>
                          <div className="p-2 bg-zinc-50 dark:bg-zinc-900/50 rounded-lg border border-gray-150 dark:border-zinc-800">
                            <span className="text-[9px] font-bold text-zinc-400 uppercase block">Technical</span>
                            <span className="font-mono font-bold text-sm">
                              {analysis.technical_rating ?? '--'}/10
                            </span>
                          </div>
                          <div className="p-2 bg-zinc-50 dark:bg-zinc-900/50 rounded-lg border border-gray-150 dark:border-zinc-800">
                            <span className="text-[9px] font-bold text-zinc-400 uppercase block">Problem</span>
                            <span className="font-mono font-bold text-sm">
                              {analysis.problem_solving_rating ?? '--'}/10
                            </span>
                          </div>
                          <div className="p-2 bg-zinc-50 dark:bg-zinc-900/50 rounded-lg border border-gray-150 dark:border-zinc-800">
                            <span className="text-[9px] font-bold text-zinc-400 uppercase block">Comm</span>
                            <span className="font-mono font-bold text-sm">
                              {analysis.communication_rating ?? '--'}/10
                            </span>
                          </div>
                          <div className="p-2 bg-zinc-50 dark:bg-zinc-900/50 rounded-lg border border-gray-150 dark:border-zinc-800 col-span-2 sm:col-span-1">
                            <span className="text-[9px] font-bold text-zinc-400 uppercase block">Role Fit</span>
                            <span className="font-mono font-bold text-sm">
                              {analysis.role_fit_rating ?? '--'}/10
                            </span>
                          </div>
                        </div>

                        {analysis.summary && (
                          <p className="text-[11px] text-zinc-600 dark:text-zinc-300 leading-relaxed">
                            {analysis.summary}
                          </p>
                        )}

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {analysis.strengths?.length > 0 && (
                            <div className="space-y-1">
                              <span className="text-[10px] font-bold text-accent uppercase tracking-wider flex items-center gap-1">
                                <CheckCircle className="w-3 h-3" /> Strengths
                              </span>
                              <ul className="list-disc list-inside text-[11px] text-zinc-600 dark:text-zinc-400 space-y-0.5">
                                {analysis.strengths.map((s: string, i: number) => (
                                  <li key={i}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {analysis.areas_to_improve?.length > 0 && (
                            <div className="space-y-1">
                              <span className="text-[10px] font-bold text-amber-500 uppercase tracking-wider flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3" /> Areas to Probe
                              </span>
                              <ul className="list-disc list-inside text-[11px] text-zinc-600 dark:text-zinc-400 space-y-0.5">
                                {analysis.areas_to_improve.map((s: string, i: number) => (
                                  <li key={i}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>

                        {analysis.follow_up_questions?.length > 0 && (
                          <div className="p-3 rounded-lg bg-primary/5 border border-primary/15 space-y-1">
                            <span className="text-[10px] font-bold text-primary flex items-center gap-1">
                              <MessageSquare className="w-3 h-3" /> Follow-up Questions
                            </span>
                            <ul className="list-disc list-inside text-[11px] text-zinc-700 dark:text-zinc-300 space-y-0.5">
                              {analysis.follow_up_questions.map((q: string, i: number) => (
                                <li key={i}>{q}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/20 text-[11px] text-amber-600 dark:text-amber-400">
                        This round is saved and pending evaluation. Click <strong>Evaluate Round</strong> to analyze it independently against the approved campaign rubric.
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
