import { useEffect, useState, useRef } from 'react'
import { createPortal } from 'react-dom'
import { motion } from 'framer-motion'
import {
  X,
  Users,
  Send,
  AlertTriangle,
  CheckCircle2,
  RotateCcw,
  Mail,
} from 'lucide-react'
import { api } from '../utils/api'

interface Recipient {
  candidate_id: number
  name: string
  email: string
  email_valid: boolean
  has_assessment: boolean
  has_active_link: boolean
  invitation_status: string
  eligible: boolean
  ineligible_reason: string | null
  already_invited: boolean
  default_selected: boolean
}

interface BulkEmailModalProps {
  isOpen: boolean
  campaignId: number
  campaignTitle: string
  onClose: () => void
  onCompleted: () => void
}

function statusPill(status: string) {
  switch (status) {
    case 'delivered':
      return 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500'
    case 'sent':
      return 'bg-primary/10 border-primary/20 text-primary'
    case 'queued':
      return 'bg-sky-500/10 border-sky-500/20 text-sky-500'
    case 'bounced':
    case 'failed':
      return 'bg-red-500/10 border-red-500/20 text-red-500'
    default:
      return 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
  }
}

export default function BulkEmailModal({
  isOpen,
  campaignId,
  campaignTitle,
  onClose,
  onCompleted,
}: BulkEmailModalProps) {
  const [step, setStep] = useState<'review' | 'confirm' | 'progress'>('review')
  const [recipients, setRecipients] = useState<Recipient[]>([])
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set())
  const [meta, setMeta] = useState({ total: 0, eligible: 0, invited: 0, invalid: 0 })
  const [templates, setTemplates] = useState<any[]>([])
  const [templateType, setTemplateType] = useState('assessment_invitation')
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [loading, setLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [batchId, setBatchId] = useState<string | null>(null)
  const [batchStatus, setBatchStatus] = useState<any>(null)
  const [previewCandidateId, setPreviewCandidateId] = useState<number | null>(null)
  const [previewData, setPreviewData] = useState<{ to: string; name: string; subject: string; body: string; reused: boolean } | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    if (!isOpen) {
      if (pollRef.current) clearInterval(pollRef.current)
      return
    }
    setStep('review')
    setError(null)
    setBatchId(null)
    setBatchStatus(null)
    setPreviewCandidateId(null)
    setPreviewData(null)
    setLoading(true)

    Promise.all([
      api.getCampaignEmailRecipients(campaignId),
      api.getEmailTemplates(),
    ])
      .then(([recRes, tplRes]) => {
        const list: Recipient[] = recRes.recipients || []
        setRecipients(list)
        setMeta({
          total: recRes.total_candidates ?? list.length,
          eligible: recRes.eligible_count ?? 0,
          invited: recRes.already_invited_count ?? 0,
          invalid: recRes.invalid_email_count ?? 0,
        })
        setSelectedIds(new Set(list.filter((r) => r.default_selected).map((r) => r.candidate_id)))

        const tpls = tplRes.templates || []
        setTemplates(tpls)
        const initial = tpls.find((t: any) => t.key === 'assessment_invitation') || tpls[0]
        if (initial) {
          setTemplateType(initial.key)
          setSubject(initial.subject)
          setBody(initial.body)
        }
      })
      .catch((err: any) => setError(err.message || 'Could not load recipients.'))
      .finally(() => setLoading(false))

    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [isOpen, campaignId])

  const startPolling = (id: string) => {
    if (pollRef.current) clearInterval(pollRef.current)
    const poll = async () => {
      try {
        const res = await api.getEmailBatchStatus(id)
        setBatchStatus(res)
        if (res.done) {
          if (pollRef.current) clearInterval(pollRef.current)
          pollRef.current = null
          onCompleted()
        }
      } catch {
        // stop silently on unmount / error
      }
    }
    poll()
    pollRef.current = setInterval(poll, 1200)
  }

  const toggleCandidate = (id: number, eligible: boolean) => {
    if (!eligible) return
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const selectAllEligible = () => {
    setSelectedIds(new Set(recipients.filter((r) => r.eligible).map((r) => r.candidate_id)))
  }

  const clearSelection = () => {
    setSelectedIds(new Set())
  }

  const loadPersonalizedPreview = async (candId: number) => {
    setPreviewCandidateId(candId)
    setPreviewLoading(true)
    setError(null)
    try {
      const p = await api.previewCandidateEmail({
        candidate_id: candId,
        template_type: templateType,
        subject,
        body,
      })
      setPreviewData({
        to: p.to || '',
        name: p.candidate_name || '',
        subject: p.preview_subject || subject,
        body: p.preview_body || body,
        reused: Boolean(p.link_reused),
      })
    } catch (err: any) {
      setError(err.message || 'Could not load personalized preview.')
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleEnterConfirm = () => {
    setStep('confirm')
    const firstSelected = Array.from(selectedIds)[0]
    if (firstSelected) {
      loadPersonalizedPreview(firstSelected)
    }
  }

  const handleConfirmSend = async () => {
    if (submitting || selectedIds.size === 0) return
    setSubmitting(true)
    setError(null)
    try {
      const res = await api.sendBulkCampaignEmails(campaignId, {
        candidate_ids: Array.from(selectedIds),
        template_type: templateType,
        subject,
        body,
        recruiter_approved: true,
        skip_already_invited: false,
      })
      setBatchId(res.batch_id)
      setStep('progress')
      startPolling(res.batch_id)
    } catch (err: any) {
      setError(err.message || 'Bulk email dispatch failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleRetryFailed = async () => {
    if (!batchId) return
    try {
      await api.retryFailedEmailBatch(batchId)
      startPolling(batchId)
    } catch (err: any) {
      setError(err.message || 'Could not retry failed emails.')
    }
  }

  if (!isOpen) return null

  const selectedCount = selectedIds.size
  const counts = batchStatus?.counts || { queued: 0, sent: 0, delivered: 0, bounced: 0, failed: 0 }
  const totalBatch = batchStatus?.total || selectedCount
  const donePct = totalBatch > 0 ? Math.round(((batchStatus?.completed || 0) / totalBatch) * 100) : 0

  return createPortal(
    <div className="fixed inset-0 z-[9995] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="w-full max-w-3xl max-h-[90vh] flex flex-col rounded-2xl border border-gray-200/80 dark:border-zinc-800 bg-white dark:bg-zinc-950 shadow-2xl overflow-hidden text-left"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-100 dark:border-zinc-900 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-primary/10 text-primary flex items-center justify-center">
              <Users className="w-4.5 h-4.5" />
            </div>
            <div>
              <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white">
                Email All Candidates — {campaignTitle}
              </h3>
              <p className="text-[11px] text-zinc-400">
                Individual personalized emails (never CC/BCC). Each candidate receives only their own private link.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-900 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 overflow-y-auto flex-1 space-y-5 text-xs">
          {loading ? (
            <div className="py-12 flex items-center justify-center gap-2 text-zinc-400">
              <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
              Checking recipient eligibility...
            </div>
          ) : step === 'review' ? (
            <>
              {/* Eligibility Summary Strip */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900">
                  <div className="text-[10px] font-bold uppercase text-zinc-400">Total</div>
                  <div className="text-lg font-display font-extrabold text-zinc-900 dark:text-white">{meta.total}</div>
                </div>
                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900">
                  <div className="text-[10px] font-bold uppercase text-zinc-400">Eligible</div>
                  <div className="text-lg font-display font-extrabold text-accent">{meta.eligible}</div>
                </div>
                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900">
                  <div className="text-[10px] font-bold uppercase text-zinc-400">Already Invited</div>
                  <div className="text-lg font-display font-extrabold text-primary">{meta.invited}</div>
                </div>
                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900">
                  <div className="text-[10px] font-bold uppercase text-zinc-400">Excluded / Invalid</div>
                  <div className="text-lg font-display font-extrabold text-amber-500">{meta.invalid}</div>
                </div>
              </div>

              {/* Recipient Selection Table */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                    Select Recipients ({selectedCount} selected)
                  </span>
                  <div className="flex items-center gap-2">
                    <button type="button" onClick={selectAllEligible} className="text-[11px] font-bold text-primary hover:underline cursor-pointer">
                      Select all eligible
                    </button>
                    <span className="text-zinc-300 dark:text-zinc-700">|</span>
                    <button type="button" onClick={clearSelection} className="text-[11px] font-semibold text-zinc-400 hover:text-zinc-600 cursor-pointer">
                      Clear
                    </button>
                  </div>
                </div>

                <div className="max-h-52 overflow-y-auto rounded-xl border border-gray-200 dark:border-zinc-800">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-zinc-50 dark:bg-zinc-900 text-[10px] uppercase tracking-wider text-zinc-400 border-b border-gray-200 dark:border-zinc-800">
                      <tr>
                        <th className="p-2.5 w-8"></th>
                        <th className="p-2.5">Candidate</th>
                        <th className="p-2.5">Email</th>
                        <th className="p-2.5 text-center">Portal Link</th>
                        <th className="p-2.5 text-center">Status</th>
                        <th className="p-2.5 text-right">Eligibility</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-zinc-900">
                      {recipients.map((r) => (
                        <tr
                          key={r.candidate_id}
                          onClick={() => toggleCandidate(r.candidate_id, r.eligible)}
                          className={`${r.eligible ? 'cursor-pointer hover:bg-zinc-50/70 dark:hover:bg-zinc-900/40' : 'opacity-60'}`}
                        >
                          <td className="p-2.5">
                            <input
                              type="checkbox"
                              disabled={!r.eligible}
                              checked={selectedIds.has(r.candidate_id)}
                              onChange={() => toggleCandidate(r.candidate_id, r.eligible)}
                              onClick={(e) => e.stopPropagation()}
                              className="accent-primary"
                            />
                          </td>
                          <td className="p-2.5 font-bold text-zinc-900 dark:text-white">{r.name}</td>
                          <td className="p-2.5 font-mono text-[11px] text-zinc-500">{r.email || '—'}</td>
                          <td className="p-2.5 text-center">
                            {r.eligible ? (
                              <span className={`inline-flex px-2 py-0.5 rounded-full text-[9px] font-bold border ${
                                r.has_active_link
                                  ? 'bg-accent/10 border-accent/20 text-accent'
                                  : 'bg-sky-500/10 border-sky-500/20 text-sky-500'
                              }`}>
                                {r.has_active_link ? 'Reused' : 'Auto-created'}
                              </span>
                            ) : (
                              <span className="text-[10px] text-zinc-400">—</span>
                            )}
                          </td>
                          <td className="p-2.5 text-center">
                            <span className={`inline-flex px-2 py-0.5 rounded-full text-[9px] font-bold uppercase border ${statusPill(r.invitation_status)}`}>
                              {r.invitation_status.replace('_', ' ')}
                            </span>
                          </td>
                          <td className="p-2.5 text-right text-[10px] font-semibold">
                            {r.eligible ? (
                              <span className="text-accent">Eligible</span>
                            ) : (
                              <span className="text-amber-500">{r.ineligible_reason}</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Template & Message Editor */}
              <div className="space-y-3 pt-2 border-t border-gray-100 dark:border-zinc-900">
                <div className="flex flex-wrap gap-2">
                  {templates.map((tpl) => (
                    <button
                      key={tpl.key}
                      type="button"
                      onClick={() => {
                        setTemplateType(tpl.key)
                        setSubject(tpl.subject)
                        setBody(tpl.body)
                      }}
                      className={`px-3 py-1.5 rounded-lg border text-[11px] font-bold cursor-pointer ${
                        templateType === tpl.key
                          ? 'bg-primary/10 border-primary/40 text-primary'
                          : 'bg-zinc-50 dark:bg-zinc-900/40 border-gray-200 dark:border-zinc-800 text-zinc-500'
                      }`}
                    >
                      {tpl.label}
                    </button>
                  ))}
                </div>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white text-xs"
                />
                <textarea
                  rows={5}
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white font-mono text-[11px]"
                />
              </div>
            </>
          ) : step === 'confirm' ? (
            <div className="space-y-4">
              <div className="text-center space-y-2 py-2">
                <div className="w-12 h-12 rounded-2xl bg-primary/10 text-primary flex items-center justify-center mx-auto">
                  <Mail className="w-6 h-6" />
                </div>
                <h4 className="text-base font-display font-bold text-zinc-900 dark:text-white">
                  Confirm Bulk Dispatch
                </h4>
                <p className="text-sm text-zinc-600 dark:text-zinc-300 leading-relaxed">
                  You are about to send assessment invitations to <strong>{selectedCount}</strong> candidate{selectedCount === 1 ? '' : 's'}. Continue?
                </p>
                <p className="text-[11px] text-zinc-400">
                  Each candidate receives a separate personalized email with their own unique assessment link via ClearHire Brevo SMTP.
                </p>
              </div>

              {/* Per-candidate personalized preview inspector */}
              <div className="rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/40 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-200 dark:border-zinc-800 pb-2.5">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                    Preview Personalized Email
                  </span>
                  <select
                    value={previewCandidateId ?? ''}
                    onChange={(e) => {
                      const id = Number(e.target.value)
                      if (id) loadPersonalizedPreview(id)
                    }}
                    className="px-2.5 py-1 rounded-lg border border-gray-200 dark:border-zinc-700 bg-white dark:bg-zinc-950 text-xs text-zinc-800 dark:text-zinc-200"
                  >
                    {recipients
                      .filter((r) => selectedIds.has(r.candidate_id))
                      .map((r) => (
                        <option key={r.candidate_id} value={r.candidate_id}>
                          {r.name} ({r.email})
                        </option>
                      ))}
                  </select>
                </div>

                {previewLoading ? (
                  <div className="py-6 text-center text-xs text-zinc-400">Rendering personalized email...</div>
                ) : previewData ? (
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="text-zinc-500">
                        To: <span className="font-mono text-zinc-800 dark:text-zinc-200">{previewData.to}</span>
                      </span>
                      <span className="text-[10px] font-bold text-accent">
                        {previewData.reused ? 'Existing link reused' : 'Unique link auto-created'}
                      </span>
                    </div>
                    <div className="text-xs font-bold text-zinc-900 dark:text-white">{previewData.subject}</div>
                    <pre className="whitespace-pre-wrap font-sans text-[11px] text-zinc-700 dark:text-zinc-200 leading-relaxed max-h-44 overflow-y-auto bg-white dark:bg-zinc-950/60 p-3 rounded-lg border border-gray-150 dark:border-zinc-900">
                      {previewData.body}
                    </pre>
                  </div>
                ) : null}
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="space-y-2">
                <div className="flex justify-between text-xs font-bold">
                  <span className="text-zinc-800 dark:text-zinc-200">
                    {batchStatus?.done ? 'Sending Complete' : 'Sending in progress...'}
                  </span>
                  <span className="font-mono text-primary">{donePct}%</span>
                </div>
                <div className="h-2.5 w-full rounded-full bg-zinc-100 dark:bg-zinc-900 overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full transition-all duration-300"
                    style={{ width: `${donePct}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                <div className="p-3 rounded-xl bg-sky-500/10 border border-sky-500/20">
                  <div className="text-[10px] font-bold uppercase text-sky-500">Queued</div>
                  <div className="text-lg font-mono font-bold text-sky-500">{counts.queued}</div>
                </div>
                <div className="p-3 rounded-xl bg-primary/10 border border-primary/20">
                  <div className="text-[10px] font-bold uppercase text-primary">Sent</div>
                  <div className="text-lg font-mono font-bold text-primary">{counts.sent}</div>
                </div>
                <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
                  <div className="text-[10px] font-bold uppercase text-emerald-500">Delivered</div>
                  <div className="text-lg font-mono font-bold text-emerald-500">{counts.delivered}</div>
                </div>
                <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20">
                  <div className="text-[10px] font-bold uppercase text-red-500">Failed</div>
                  <div className="text-lg font-mono font-bold text-red-500">{counts.failed}</div>
                </div>
              </div>

              {batchStatus?.items?.length > 0 && (
                <div className="max-h-56 overflow-y-auto rounded-xl border border-gray-200 dark:border-zinc-800 divide-y divide-gray-100 dark:divide-zinc-900">
                  {batchStatus.items.map((item: any) => (
                    <div key={item.id} className="px-3 py-2 flex items-center justify-between gap-2 text-[11px]">
                      <div className="min-w-0">
                        <div className="font-mono text-zinc-800 dark:text-zinc-200 truncate">{item.recipient_email}</div>
                        {item.error_message && (
                          <div className="text-[10px] text-red-500">{item.error_message}</div>
                        )}
                      </div>
                      <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase border flex-shrink-0 ${statusPill(item.status)}`}>
                        {item.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {batchStatus?.done && counts.failed === 0 && (
                <div className="p-3 rounded-xl bg-accent/10 border border-accent/20 text-accent flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />
                  All queued emails were handed off to Brevo SMTP.
                </div>
              )}
            </div>
          )}

          {error && (
            <div className="p-3 rounded-xl bg-red-500/5 border border-red-500/20 text-red-500 flex items-center gap-2 font-medium">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-100 dark:border-zinc-900 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border border-gray-200 dark:border-zinc-700 text-xs font-semibold text-zinc-600 dark:text-zinc-300 cursor-pointer"
          >
            {step === 'progress' ? 'Close' : 'Cancel'}
          </button>

          <div className="flex items-center gap-2">
            {step === 'review' && (
              <button
                type="button"
                disabled={selectedCount === 0 || !subject.trim() || !body.trim()}
                onClick={handleEnterConfirm}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold cursor-pointer"
              >
                Preview &amp; Continue ({selectedCount})
              </button>
            )}

            {step === 'confirm' && (
              <>
                <button
                  type="button"
                  onClick={() => setStep('review')}
                  className="px-4 py-2 rounded-xl border border-gray-200 dark:border-zinc-700 text-xs font-semibold text-zinc-600 dark:text-zinc-300 cursor-pointer"
                >
                  Back
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleConfirmSend}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold cursor-pointer"
                >
                  <Send className="w-3.5 h-3.5" />
                  {submitting ? 'Queueing...' : 'Approve & Send All'}
                </button>
              </>
            )}

            {step === 'progress' && batchStatus?.done && counts.failed > 0 && (
              <button
                type="button"
                onClick={handleRetryFailed}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Retry Failed ({counts.failed})
              </button>
            )}
          </div>
        </div>
      </motion.div>
    </div>,
    document.body
  )
}
