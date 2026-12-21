import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { motion } from 'framer-motion'
import {
  X,
  Mail,
  Eye,
  Send,
  Edit3,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../utils/api'

interface EmailTemplate {
  key: string
  label: string
  description: string
  subject: string
  body: string
}

interface EmailComposerModalProps {
  isOpen: boolean
  candidateId: number
  candidateName: string
  candidateEmail: string
  defaultTemplate?: string
  onClose: () => void
  onSent: (result: any) => void
}

const PLACEHOLDERS = [
  '{{candidate_name}}',
  '{{company_name}}',
  '{{job_title}}',
  '{{assessment_link}}',
  '{{recruiter_name}}',
]

export default function EmailComposerModal({
  isOpen,
  candidateId,
  candidateName,
  candidateEmail,
  defaultTemplate = 'assessment_invitation',
  onClose,
  onSent,
}: EmailComposerModalProps) {
  const [templates, setTemplates] = useState<EmailTemplate[]>([])
  const [templateType, setTemplateType] = useState(defaultTemplate)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [mode, setMode] = useState<'edit' | 'preview'>('edit')
  const [previewSubject, setPreviewSubject] = useState('')
  const [previewBody, setPreviewBody] = useState('')
  const [assessmentUrl, setAssessmentUrl] = useState('')
  const [linkReused, setLinkReused] = useState(false)
  const [linkExpiresAt, setLinkExpiresAt] = useState<string | null>(null)
  const [hasActiveLink, setHasActiveLink] = useState(false)
  const [loading, setLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!isOpen) return
    setMode('edit')
    setError(null)
    setSuccessMsg(null)
    setTemplateType(defaultTemplate)
    setLoading(true)

    Promise.all([
      api.getEmailTemplates(),
      api.previewCandidateEmail({ candidate_id: candidateId, template_type: defaultTemplate }),
    ])
      .then(([tplRes, previewRes]) => {
        setTemplates(tplRes.templates || [])
        const populatedSubject = previewRes.preview_subject || previewRes.subject_template || ''
        const populatedBody = previewRes.preview_body || previewRes.body_template || ''
        setSubject(populatedSubject)
        setBody(populatedBody)
        setPreviewSubject(populatedSubject)
        setPreviewBody(populatedBody)
        setAssessmentUrl(previewRes.assessment_url || '')
        setLinkReused(Boolean(previewRes.link_reused))
        setLinkExpiresAt(previewRes.link_expires_at || null)
        setHasActiveLink(Boolean(previewRes.has_active_link))
      })
      .catch((err: any) => {
        setError(err.message || 'Could not load email composer.')
      })
      .finally(() => setLoading(false))
  }, [isOpen, candidateId, defaultTemplate])

  const handleTemplateChange = async (newType: string) => {
    setTemplateType(newType)
    setError(null)
    try {
      const p = await api.previewCandidateEmail({
        candidate_id: candidateId,
        template_type: newType,
      })
      const populatedSubject = p.preview_subject || p.subject_template || ''
      const populatedBody = p.preview_body || p.body_template || ''
      setSubject(populatedSubject)
      setBody(populatedBody)
      setPreviewSubject(populatedSubject)
      setPreviewBody(populatedBody)
      if (p.assessment_url) setAssessmentUrl(p.assessment_url)
      setLinkReused(Boolean(p.link_reused))
      setLinkExpiresAt(p.link_expires_at || null)
      setHasActiveLink(Boolean(p.has_active_link))
    } catch (err: any) {
      const found = templates.find((t) => t.key === newType)
      if (found) {
        setSubject(found.subject)
        setBody(found.body)
      }
      setError(err.message || 'Could not populate selected template.')
    }
  }

  const handleOpenPreview = async () => {
    setError(null)
    try {
      const p = await api.previewCandidateEmail({
        candidate_id: candidateId,
        template_type: templateType,
        subject,
        body,
      })
      setPreviewSubject(p.preview_subject || subject)
      setPreviewBody(p.preview_body || body)
      setMode('preview')
    } catch (err: any) {
      setError(err.message || 'Could not render email preview.')
    }
  }

  const handleApproveAndSend = async () => {
    if (sending) return
    setSending(true)
    setError(null)
    setSuccessMsg(null)
    try {
      const result = await api.sendCandidateEmail({
        candidate_id: candidateId,
        template_type: templateType,
        subject,
        body,
        recruiter_approved: true,
      })
      if (result.status === 'failed') {
        setError(result.error_message || 'Email failed to send.')
      } else {
        setSuccessMsg(`Email accepted by SMTP and marked as "${result.status}" for ${candidateEmail}.`)
        onSent(result)
      }
    } catch (err: any) {
      setError(err.message || 'Failed to send email.')
    } finally {
      setSending(false)
    }
  }

  if (!isOpen) return null

  return createPortal(
    <div className="fixed inset-0 z-[9995] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-2xl border border-gray-200/80 dark:border-zinc-800 bg-white dark:bg-zinc-950 shadow-2xl overflow-hidden text-left"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-100 dark:border-zinc-900 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-primary/10 text-primary flex items-center justify-center">
              <Mail className="w-4.5 h-4.5" />
            </div>
            <div>
              <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white">
                Send Email to {candidateName}
              </h3>
              <p className="text-[11px] text-zinc-400">
                To: <span className="font-mono text-zinc-600 dark:text-zinc-300">{candidateEmail || 'Missing email'}</span>
                {hasActiveLink && (
                  <span className="ml-2 inline-flex items-center gap-1 text-accent font-semibold">
                    · {linkReused ? 'Existing portal link inserted' : 'New portal link inserted'}
                    {linkExpiresAt ? ` (expires ${new Date(linkExpiresAt).toLocaleDateString()})` : ''}
                  </span>
                )}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-900 cursor-pointer"
            aria-label="Close email composer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 overflow-y-auto space-y-4 flex-1 text-xs">
          {loading ? (
            <div className="py-12 flex items-center justify-center gap-2 text-zinc-400">
              <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
              Preparing personalized draft...
            </div>
          ) : (
            <>
              {/* Template selector */}
              <div className="space-y-1.5">
                <label className="text-[10px] font-bold uppercase tracking-wider text-zinc-400 block">
                  Email Template
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {templates.map((tpl) => (
                    <button
                      key={tpl.key}
                      type="button"
                      onClick={() => handleTemplateChange(tpl.key)}
                      className={`px-3 py-2 rounded-xl border text-[11px] font-bold text-left transition-all cursor-pointer ${
                        templateType === tpl.key
                          ? 'bg-primary/10 border-primary/40 text-primary'
                          : 'bg-zinc-50 dark:bg-zinc-900/40 border-gray-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-300 hover:border-primary/20'
                      }`}
                    >
                      {tpl.label}
                    </button>
                  ))}
                </div>
              </div>

              {mode === 'edit' ? (
                <>
                  <div className="space-y-1">
                    <label className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                      Subject
                    </label>
                    <input
                      type="text"
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white text-xs focus:outline-none"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between flex-wrap gap-2">
                      <label className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                        Message Body
                      </label>
                      <div className="flex flex-wrap gap-1">
                        {PLACEHOLDERS.map((ph) => (
                          <button
                            key={ph}
                            type="button"
                            onClick={() => {
                              const insertVal = ph === '{{assessment_link}}' && assessmentUrl ? assessmentUrl : ph
                              setBody((prev) => `${prev}${prev.endsWith(' ') || prev.endsWith('\n') ? '' : ' '}${insertVal}`)
                            }}
                            className="px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 text-[9px] font-mono text-primary hover:bg-primary/10 cursor-pointer"
                          >
                            {ph === '{{assessment_link}}' && assessmentUrl ? 'Insert Candidate Link' : ph}
                          </button>
                        ))}
                      </div>
                    </div>
                    <textarea
                      rows={9}
                      value={body}
                      onChange={(e) => setBody(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white font-mono text-[11px] leading-relaxed focus:outline-none resize-y"
                    />
                    {assessmentUrl && !body.includes(assessmentUrl) && !body.includes('{{assessment_link}}') && (
                      <div className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-600 dark:text-amber-400 text-[11px]">
                        <span>The candidate’s assessment link is not currently in the message body.</span>
                        <button
                          type="button"
                          onClick={() => setBody((prev) => `${prev.trimEnd()}\n\n${assessmentUrl}`)}
                          className="font-bold underline flex-shrink-0 cursor-pointer"
                        >
                          Insert Candidate Link
                        </button>
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <div className="rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/40 p-4 space-y-3">
                  <div className="border-b border-gray-200 dark:border-zinc-800 pb-2.5 space-y-1">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                      Preview (Sent via ClearHire Brevo SMTP)
                    </div>
                    <div className="text-xs font-semibold text-zinc-500">
                      To: <span className="font-mono text-zinc-800 dark:text-zinc-200">{candidateEmail}</span>
                    </div>
                    <div className="text-sm font-bold text-zinc-900 dark:text-white">
                      {previewSubject}
                    </div>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-xs text-zinc-700 dark:text-zinc-200 leading-relaxed">
                    {previewBody}
                  </pre>
                </div>
              )}

              <div className="flex items-start gap-2 p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 text-[11px] text-zinc-500 dark:text-zinc-400">
                <ShieldCheck className="w-4 h-4 text-accent flex-shrink-0 mt-0.5" />
                <span>
                  Candidate details and their unique private portal link are populated automatically—no copying or pasting needed. Nothing is sent until you click <strong>Approve &amp; Send</strong>, and raw tokens are redacted from email history logs.
                </span>
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-red-500/5 border border-red-500/20 text-red-500 flex items-center gap-2 font-medium">
                  <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {successMsg && (
                <div className="p-3 rounded-xl bg-accent/10 border border-accent/20 text-accent flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
                  <span>{successMsg}</span>
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-100 dark:border-zinc-900 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border border-gray-200 dark:border-zinc-700 text-xs font-semibold text-zinc-600 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-900 cursor-pointer"
          >
            Cancel
          </button>

          <div className="flex items-center gap-2">
            {mode === 'edit' ? (
              <button
                type="button"
                onClick={handleOpenPreview}
                disabled={loading || !subject.trim() || !body.trim()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-primary/30 bg-primary/10 text-primary text-xs font-bold hover:bg-primary/15 cursor-pointer disabled:opacity-50"
              >
                <Eye className="w-3.5 h-3.5" />
                Preview
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setMode('edit')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-gray-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-200 text-xs font-bold hover:bg-zinc-50 dark:hover:bg-zinc-900 cursor-pointer"
              >
                <Edit3 className="w-3.5 h-3.5" />
                Back to Edit
              </button>
            )}

            <button
              type="button"
              onClick={handleApproveAndSend}
              disabled={sending || loading || !subject.trim() || !body.trim() || Boolean(successMsg)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold shadow-sm cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" />
              {sending ? 'Sending...' : 'Approve & Send'}
            </button>
          </div>
        </div>
      </motion.div>
    </div>,
    document.body
  )
}
