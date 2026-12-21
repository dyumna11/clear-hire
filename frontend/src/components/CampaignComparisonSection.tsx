import { useMemo, useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import {
  BarChart3,
  Table2,
  Trophy,
  Users,
  TrendingUp,
  CheckCircle2,
  ArrowUpDown,
  Link2,
  Mail,
  Check,
} from 'lucide-react'

export interface ComparisonCandidate {
  rank: number
  candidate_id: number
  name: string
  email: string
  status: string
  has_resume: boolean
  invitation_status?: string
  last_email_at?: string | null
  assessment_id: number | null
  assessment_round: string | null
  coding_score: number | null
  mcq_score: number | null
  problem_solving_score: number | null
  communication_score: number | null
  overall_score: number | null
  match_percentage: number | null
  recommendation: string | null
  confidence_score: number | null
  mandatory_requirements_met: boolean | null
  meets_threshold: boolean | null
}

export interface CampaignComparisonData {
  campaign_id: number
  campaign_title: string
  minimum_scores: { coding: number; overall: number }
  summary: {
    total_candidates: number
    assessed_count: number
    evaluated_count: number
    avg_overall_score: number
    top_candidate_name: string | null
    meets_threshold_count: number
  }
  candidates: ComparisonCandidate[]
}

interface CampaignComparisonSectionProps {
  comparison: CampaignComparisonData | null
  loading: boolean
  darkMode: boolean
  onOpenCandidate: (candidateId: number) => void
  onCopyLink?: (candidateId: number) => Promise<void>
  onSendEmail?: (candidate: ComparisonCandidate) => void
  onEmailAll?: () => void
  copiedCandidateId?: number | null
}

type SortKey =
  | 'rank'
  | 'overall_score'
  | 'coding_score'
  | 'problem_solving_score'
  | 'mcq_score'
  | 'communication_score'
  | 'match_percentage'

function recommendationBadge(rec: string | null) {
  if (!rec) {
    return 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
  }
  const lower = rec.toLowerCase()
  if (lower.includes('strong hire')) {
    return 'bg-emerald-500/10 border-emerald-500/25 text-emerald-500'
  }
  if (lower.includes('proceed') || lower.includes('hire')) {
    if (lower.includes('no')) {
      return 'bg-red-500/10 border-red-500/20 text-red-500'
    }
    return 'bg-accent/10 border-accent/25 text-accent'
  }
  if (lower.includes('hold')) {
    return 'bg-amber-500/10 border-amber-500/25 text-amber-500'
  }
  return 'bg-red-500/10 border-red-500/20 text-red-500'
}

function invitationBadge(status?: string) {
  switch (status) {
    case 'delivered':
      return { label: 'Delivered', cls: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500' }
    case 'sent':
      return { label: 'Sent', cls: 'bg-primary/10 border-primary/20 text-primary' }
    case 'queued':
      return { label: 'Queued', cls: 'bg-sky-500/10 border-sky-500/20 text-sky-500' }
    case 'bounced':
      return { label: 'Bounced', cls: 'bg-red-500/10 border-red-500/20 text-red-500' }
    case 'failed':
      return { label: 'Failed', cls: 'bg-red-500/10 border-red-500/20 text-red-500' }
    default:
      return { label: 'Not sent', cls: 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400' }
  }
}

export default function CampaignComparisonSection({
  comparison,
  loading,
  darkMode,
  onOpenCandidate,
  onCopyLink,
  onSendEmail,
  onEmailAll,
  copiedCandidateId,
}: CampaignComparisonSectionProps) {
  const [viewMode, setViewMode] = useState<'table' | 'chart'>('table')
  const [sortKey, setSortKey] = useState<SortKey>('overall_score')
  const [sortAsc, setSortAsc] = useState(false)

  const candidates = comparison?.candidates ?? []

  const sortedCandidates = useMemo(() => {
    const copy = [...candidates]
    copy.sort((a, b) => {
      const av = a[sortKey] ?? -1
      const bv = b[sortKey] ?? -1
      if (av === bv) return a.name.localeCompare(b.name)
      return sortAsc ? av - bv : bv - av
    })
    return copy
  }, [candidates, sortKey, sortAsc])

  const chartData = useMemo(
    () =>
      candidates
        .filter((c) => c.overall_score !== null)
        .map((c) => ({
          name: c.name.split(' ')[0],
          fullName: c.name,
          Overall: c.overall_score ?? 0,
          Coding: c.coding_score ?? 0,
          'Problem Solving': c.problem_solving_score ?? 0,
          MCQ: c.mcq_score ?? 0,
          Communication: c.communication_score ?? 0,
        })),
    [candidates]
  )

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortAsc(!sortAsc)
    } else {
      setSortKey(key)
      setSortAsc(key === 'rank')
    }
  }

  const summary = comparison?.summary
  const minScores = comparison?.minimum_scores

  return (
    <div
      data-tour="candidates-list-panel"
      className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-5 text-left"
    >
      {/* Header + Table/Chart Toggle */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-primary" />
            Candidate Comparison ({summary?.total_candidates ?? 0})
          </h3>
          <p className="text-[11px] text-zinc-400 mt-0.5">
            Side-by-side ranking across assessment scores, rubric match, and minimum thresholds
            {minScores ? ` (Coding ≥ ${minScores.coding}, Overall ≥ ${minScores.overall})` : ''}.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
          {onEmailAll && (summary?.total_candidates ?? 0) > 0 && (
            <button
              type="button"
              onClick={onEmailAll}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-primary hover:bg-primary-hover text-white text-[11px] font-bold shadow-sm transition-all cursor-pointer"
            >
              <Mail className="w-3.5 h-3.5" />
              Email All Candidates
            </button>
          )}

          <div className="inline-flex items-center p-1 rounded-xl bg-zinc-100 dark:bg-zinc-900 border border-gray-200/60 dark:border-zinc-800">
          <button
            type="button"
            onClick={() => setViewMode('table')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-bold transition-all cursor-pointer ${
              viewMode === 'table'
                ? 'bg-white dark:bg-zinc-800 text-zinc-900 dark:text-white shadow-sm'
                : 'text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
            }`}
          >
            <Table2 className="w-3.5 h-3.5" />
            Table
          </button>
          <button
            type="button"
            onClick={() => setViewMode('chart')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-bold transition-all cursor-pointer ${
              viewMode === 'chart'
                ? 'bg-white dark:bg-zinc-800 text-zinc-900 dark:text-white shadow-sm'
                : 'text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200'
            }`}
          >
            <BarChart3 className="w-3.5 h-3.5" />
            Chart
          </button>
          </div>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 space-y-1">
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <Users className="w-3 h-3 text-primary" /> Candidates
          </div>
          <div className="text-lg font-display font-extrabold text-zinc-900 dark:text-white">
            {summary?.total_candidates ?? 0}
          </div>
        </div>

        <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 space-y-1">
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <TrendingUp className="w-3 h-3 text-primary" /> Avg Score
          </div>
          <div className="text-lg font-display font-extrabold font-mono text-zinc-900 dark:text-white">
            {summary?.assessed_count ? `${summary.avg_overall_score}%` : '--'}
          </div>
        </div>

        <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 space-y-1">
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <Trophy className="w-3 h-3 text-amber-500" /> Top Candidate
          </div>
          <div className="text-sm font-display font-bold text-zinc-900 dark:text-white truncate pt-1">
            {summary?.top_candidate_name || '--'}
          </div>
        </div>

        <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 space-y-1">
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <CheckCircle2 className="w-3 h-3 text-accent" /> Meet Threshold
          </div>
          <div className="text-lg font-display font-extrabold text-accent">
            {summary?.meets_threshold_count ?? 0}
            <span className="text-xs font-semibold text-zinc-400 ml-1">
              / {summary?.assessed_count ?? 0}
            </span>
          </div>
        </div>
      </div>

      {/* Content */}
      {loading ? (
        <div className="py-12 flex items-center justify-center gap-2 text-xs text-zinc-400">
          <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
          Loading candidate comparison...
        </div>
      ) : candidates.length === 0 ? (
        <div className="py-10 text-center text-xs text-zinc-400 italic border border-dashed border-gray-200 dark:border-zinc-800 rounded-xl">
          No candidates imported yet. Upload a CSV, Excel, or JSON file on the right to compare scores side by side.
        </div>
      ) : viewMode === 'chart' ? (
        chartData.length === 0 ? (
          <div className="py-10 text-center text-xs text-zinc-400 italic border border-dashed border-gray-200 dark:border-zinc-800 rounded-xl">
            No assessment scores available to chart yet.
          </div>
        ) : (
          <div className="h-80 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke={darkMode ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.06)'}
                />
                <XAxis
                  dataKey="name"
                  tick={{ fill: darkMode ? '#a1a1aa' : '#52525b', fontSize: 11 }}
                  axisLine={{ stroke: darkMode ? '#27272a' : '#e4e4e7' }}
                />
                <YAxis
                  domain={[0, 100]}
                  tick={{ fill: darkMode ? '#a1a1aa' : '#52525b', fontSize: 11 }}
                  axisLine={{ stroke: darkMode ? '#27272a' : '#e4e4e7' }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: darkMode ? '#09090b' : '#ffffff',
                    borderColor: darkMode ? '#27272a' : '#e4e4e7',
                    borderRadius: '12px',
                    fontSize: '12px',
                    color: darkMode ? '#f4f4f5' : '#18181b',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="Overall" fill="#6D5EF8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Coding" fill="#10B981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Problem Solving" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="MCQ" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Communication" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left min-w-[760px]">
            <thead>
              <tr className="border-b border-gray-100 dark:border-zinc-900 text-zinc-400 dark:text-zinc-500">
                <th className="py-2.5 pr-2 font-bold uppercase tracking-wider w-12">
                  <button type="button" onClick={() => toggleSort('rank')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    # <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 pr-3 font-bold uppercase tracking-wider">Candidate</th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('overall_score')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    Overall <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('coding_score')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    Coding <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('problem_solving_score')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    Problem <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('mcq_score')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    MCQ <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('communication_score')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    Comm <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">
                  <button type="button" onClick={() => toggleSort('match_percentage')} className="inline-flex items-center gap-1 cursor-pointer hover:text-zinc-200">
                    Match <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">Result</th>
                <th className="py-2.5 px-2 font-bold uppercase tracking-wider text-center">Invitation</th>
                <th className="py-2.5 pl-2 font-bold uppercase tracking-wider text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {sortedCandidates.map((cand, idx) => (
                <tr
                  key={cand.candidate_id}
                  className="border-b border-gray-50 dark:border-zinc-900/60 hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20 transition-colors"
                >
                  <td className="py-3 pr-2 font-mono font-bold text-zinc-400">
                    <span
                      className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[10px] font-bold ${
                        cand.rank === 1 && cand.overall_score !== null
                          ? 'bg-amber-500/15 text-amber-500 border border-amber-500/25'
                          : 'bg-zinc-100 dark:bg-zinc-900 text-zinc-500'
                      }`}
                    >
                      {cand.rank}
                    </span>
                  </td>
                  <td className="py-3 pr-3">
                    <div className="font-bold text-zinc-900 dark:text-zinc-100">{cand.name}</div>
                    <div className="text-[10px] text-zinc-400">{cand.email}</div>
                  </td>
                  <td className="py-3 px-2 text-center">
                    {cand.overall_score !== null ? (
                      <div className="flex flex-col items-center gap-1">
                        <span className="font-mono font-bold text-primary">{cand.overall_score}</span>
                        <div className="w-12 h-1 rounded-full bg-zinc-200 dark:bg-zinc-800 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              cand.meets_threshold === false ? 'bg-amber-500' : 'bg-primary'
                            }`}
                            style={{ width: `${cand.overall_score}%` }}
                          />
                        </div>
                      </div>
                    ) : (
                      <span className="text-zinc-400">--</span>
                    )}
                  </td>
                  <td className="py-3 px-2 text-center font-mono text-zinc-700 dark:text-zinc-300">
                    {cand.coding_score ?? '--'}
                  </td>
                  <td className="py-3 px-2 text-center font-mono text-zinc-700 dark:text-zinc-300">
                    {cand.problem_solving_score ?? '--'}
                  </td>
                  <td className="py-3 px-2 text-center font-mono text-zinc-700 dark:text-zinc-300">
                    {cand.mcq_score ?? '--'}
                  </td>
                  <td className="py-3 px-2 text-center font-mono text-zinc-700 dark:text-zinc-300">
                    {cand.communication_score ?? '--'}
                  </td>
                  <td className="py-3 px-2 text-center font-mono font-semibold text-zinc-800 dark:text-zinc-200">
                    {cand.match_percentage !== null ? `${Math.round(cand.match_percentage)}%` : '--'}
                  </td>
                  <td className="py-3 px-2 text-center">
                    <span
                      className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border whitespace-nowrap ${recommendationBadge(
                        cand.recommendation
                      )}`}
                    >
                      {cand.recommendation || (cand.meets_threshold === true ? 'Meets Bar' : cand.meets_threshold === false ? 'Below Bar' : 'Pending')}
                    </span>
                  </td>
                  <td className="py-3 px-2 text-center">
                    <span
                      className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border whitespace-nowrap ${
                        invitationBadge(cand.invitation_status).cls
                      }`}
                    >
                      {invitationBadge(cand.invitation_status).label}
                    </span>
                  </td>
                  <td className="py-3 pl-2 text-right">
                    <div className="inline-flex items-center justify-end gap-1.5">
                      {onCopyLink && (
                        <button
                          type="button"
                          onClick={() => onCopyLink(cand.candidate_id)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/60 text-zinc-700 dark:text-zinc-300 text-[10px] font-bold hover:border-primary/30 cursor-pointer whitespace-nowrap"
                          title="Copy unique candidate assessment link"
                        >
                          {copiedCandidateId === cand.candidate_id ? (
                            <>
                              <Check className="w-3 h-3 text-accent" /> Copied
                            </>
                          ) : (
                            <>
                              <Link2 className="w-3 h-3" /> Copy Link
                            </>
                          )}
                        </button>
                      )}
                      {onSendEmail && (
                        <button
                          type="button"
                          onClick={() => onSendEmail(cand)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-primary/10 border border-primary/20 text-primary text-[10px] font-bold hover:bg-primary/15 cursor-pointer whitespace-nowrap"
                          title="Open email composer"
                        >
                          <Mail className="w-3 h-3" /> Send Email
                        </button>
                      )}
                      <button
                        type="button"
                        data-tour={idx === 0 ? 'open-candidate-detail-btn' : undefined}
                        onClick={() => onOpenCandidate(cand.candidate_id)}
                        className="text-[11px] font-bold text-primary hover:underline cursor-pointer whitespace-nowrap pl-1"
                      >
                        Open Detail
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
