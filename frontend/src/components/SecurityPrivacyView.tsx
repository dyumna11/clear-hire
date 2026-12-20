import {
  ShieldCheck,
  Lock,
  Building2,
  EyeOff,
  ServerCog,
  CheckCircle2,
  Check,
  Minus,
  KeyRound,
  Clock,
  ShieldAlert,
} from 'lucide-react'

const SECURITY_PILLARS = [
  {
    title: 'Authentication & Access Control',
    subtitle: 'Protects recruiter accounts and workspace entry',
    icon: <Lock className="w-5 h-5 text-primary" />,
    accent: 'bg-primary/10 border-primary/20',
    items: [
      {
        label: 'bcrypt password hashing',
        detail: 'Passwords are salted and hashed with bcrypt via passlib; plaintext passwords are never stored.',
      },
      {
        label: 'Signed JWT sessions with expiry',
        detail: 'Access tokens are signed using server-managed SECRET_KEY with automatic expiration and 401 rejection on tampered or expired tokens.',
      },
      {
        label: 'Protected recruiter API routes',
        detail: 'Every workspace route enforces OAuth2 Bearer authentication via get_current_recruiter.',
      },
      {
        label: 'Isolated demo workspace',
        detail: 'Demo logins run inside a dedicated demo company with randomized non-hardcoded passwords and cannot access customer workspaces.',
      },
    ],
  },
  {
    title: 'Multi-Tenant Data Isolation',
    subtitle: 'Prevents cross-company access and IDOR',
    icon: <Building2 className="w-5 h-5 text-accent" />,
    accent: 'bg-accent/10 border-accent/20',
    items: [
      {
        label: 'Company-scoped queries everywhere',
        detail: 'Campaigns, candidates, assessments, evaluations, interviews, bulk imports, comparisons, and integrations all filter by company_id.',
      },
      {
        label: 'Anti-enumeration 404 responses',
        detail: 'Attempts to query or modify another company’s ID return 404 so record existence is never leaked.',
      },
      {
        label: 'Validated bulk file imports',
        detail: 'Uploads restrict extensions (.csv, .xlsx, .xls, .json), enforce 5 MB and 500-row limits, and clamp scores strictly to 0–100.',
      },
    ],
  },
  {
    title: 'Candidate Feedback & Link Privacy',
    subtitle: 'Shares transparency safely without exposing internal notes',
    icon: <EyeOff className="w-5 h-5 text-purple-500" />,
    accent: 'bg-purple-500/10 border-purple-500/20',
    items: [
      {
        label: '256-bit cryptographically random tokens',
        detail: 'Generated with secrets.token_urlsafe(32) and stored strictly as SHA-256 hashes — raw tokens are never saved in the database.',
      },
      {
        label: '7-day expiry & automatic revocation',
        detail: 'Every share link expires automatically after 7 days, and regenerating a link revokes the previous token.',
      },
      {
        label: 'Strict candidate-safe filtering',
        detail: 'Internal AI recommendations, recruiter reasoning, confidence scores, and mandatory threshold details are stripped before response.',
      },
      {
        label: 'Referrer & cache protection',
        detail: 'Referrer-Policy: no-referrer and Cache-Control: no-store stop feedback URLs from leaking via Referer headers or shared caches.',
      },
    ],
  },
  {
    title: 'Network, Logging & Abuse Protection',
    subtitle: 'Hardens API boundaries and protects production logs',
    icon: <ServerCog className="w-5 h-5 text-amber-500" />,
    accent: 'bg-amber-500/10 border-amber-500/20',
    items: [
      {
        label: 'Explicit CORS allowlist',
        detail: 'Wildcard origins are rejected; only explicitly configured frontend origins, methods, and headers are allowed.',
      },
      {
        label: 'Rate limiting on auth & AI routes',
        detail: 'Sliding-window limits return HTTP 429 with Retry-After on login, registration, demo login, and expensive AI generation endpoints.',
      },
      {
        label: 'Production-safe logging',
        detail: 'SQLAlchemy query echo logging is disabled in production, and log filters automatically redact bearer JWTs, URL tokens, and passwords.',
      },
      {
        label: 'Security response headers',
        detail: 'Responses set X-Content-Type-Options: nosniff, X-Frame-Options: DENY, and Referrer-Policy: no-referrer across frontend and backend.',
      },
    ],
  },
]

const VISIBILITY_MATRIX = [
  { field: 'Overall & category assessment scores', recruiter: true, candidate: true },
  { field: 'Strengths & areas for improvement', recruiter: true, candidate: true },
  { field: 'Personalized feedback & study topics', recruiter: true, candidate: true },
  { field: 'Constructive interview skill observations', recruiter: true, candidate: true },
  { field: 'AI hire recommendation & confidence score', recruiter: true, candidate: false },
  { field: 'Confidential recruiter reasoning & notes', recruiter: true, candidate: false },
  { field: 'Mandatory rubric pass/fail thresholds', recruiter: true, candidate: false },
  { field: 'Other candidates’ scores or rankings', recruiter: true, candidate: false },
]

const QUICK_STATS = [
  { label: 'Password Storage', value: 'bcrypt', icon: <KeyRound className="w-3.5 h-3.5 text-primary" /> },
  { label: 'Candidate Tokens', value: 'SHA-256', icon: <Lock className="w-3.5 h-3.5 text-accent" /> },
  { label: 'Link Expiry', value: '7 Days', icon: <Clock className="w-3.5 h-3.5 text-purple-500" /> },
  { label: 'API Isolation', value: 'Per-Company', icon: <Building2 className="w-3.5 h-3.5 text-amber-500" /> },
]

const ROADMAP_ITEMS = [
  'Role-based access control (RBAC) for hiring managers vs. admins',
  'HttpOnly, Secure, SameSite cookie sessions with Content-Security-Policy (CSP)',
  'Distributed Redis-backed rate limiting for multi-instance horizontal scaling',
  'Immutable workspace audit logs for evaluations, exports, and link generation',
]

export default function SecurityPrivacyView() {
  return (
    <div className="space-y-8 text-left">
      {/* Hero Summary Card */}
      <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-6 md:p-7 shadow-premium space-y-5">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-accent/10 border border-accent/20 text-[10px] font-bold text-accent uppercase tracking-wider">
              <ShieldCheck className="w-3.5 h-3.5" />
              Active Safeguards
            </div>
            <h2 className="text-2xl font-display font-extrabold text-zinc-900 dark:text-white">
              Security & Privacy Center
            </h2>
            <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 leading-relaxed">
              ClearHire is built to keep recruiter evaluations private, isolate every company’s hiring data, and give candidates constructive feedback without exposing internal decision notes. Below is an accurate summary of the protections currently enforced in this application.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 pt-2 border-t border-gray-100 dark:border-zinc-900">
          {QUICK_STATS.map((stat) => (
            <div
              key={stat.label}
              className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-900/40 border border-gray-150 dark:border-zinc-900 flex items-center gap-3"
            >
              <div className="w-8 h-8 rounded-lg bg-white dark:bg-zinc-950 border border-gray-150 dark:border-zinc-800 flex items-center justify-center flex-shrink-0">
                {stat.icon}
              </div>
              <div className="min-w-0">
                <div className="text-[10px] font-bold uppercase tracking-wider text-zinc-400 truncate">
                  {stat.label}
                </div>
                <div className="text-sm font-display font-extrabold text-zinc-900 dark:text-white">
                  {stat.value}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Four Security Pillars */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {SECURITY_PILLARS.map((pillar) => (
          <div
            key={pillar.title}
            className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4"
          >
            <div className="flex items-center gap-3 pb-3 border-b border-gray-100 dark:border-zinc-900">
              <div className={`w-10 h-10 rounded-xl border flex items-center justify-center flex-shrink-0 ${pillar.accent}`}>
                {pillar.icon}
              </div>
              <div>
                <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white">
                  {pillar.title}
                </h3>
                <p className="text-[11px] text-zinc-400">{pillar.subtitle}</p>
              </div>
            </div>

            <ul className="space-y-3">
              {pillar.items.map((item) => (
                <li key={item.label} className="flex items-start gap-2.5 text-xs">
                  <CheckCircle2 className="w-4 h-4 text-accent flex-shrink-0 mt-0.5" />
                  <div className="space-y-0.5">
                    <div className="font-bold text-zinc-800 dark:text-zinc-200">{item.label}</div>
                    <p className="text-[11px] text-zinc-500 dark:text-zinc-400 leading-relaxed">
                      {item.detail}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* Recruiter vs Candidate Data Visibility Matrix */}
      <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4">
        <div>
          <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white">
            Data Visibility: Recruiter vs. Candidate
          </h3>
          <p className="text-xs text-zinc-400 mt-0.5">
            Exact separation enforced by ClearHire’s candidate portal API before returning any feedback link.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left min-w-[520px]">
            <thead>
              <tr className="border-b border-gray-100 dark:border-zinc-900 text-zinc-400 dark:text-zinc-500">
                <th className="py-2.5 pr-4 font-bold uppercase tracking-wider">Data Category</th>
                <th className="py-2.5 px-4 font-bold uppercase tracking-wider text-center w-36">Recruiter Workspace</th>
                <th className="py-2.5 pl-4 font-bold uppercase tracking-wider text-center w-36">Candidate Link</th>
              </tr>
            </thead>
            <tbody>
              {VISIBILITY_MATRIX.map((row) => (
                <tr
                  key={row.field}
                  className="border-b border-gray-50 dark:border-zinc-900/60 hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20 transition-colors"
                >
                  <td className="py-3 pr-4 font-medium text-zinc-700 dark:text-zinc-300">
                    {row.field}
                  </td>
                  <td className="py-3 px-4 text-center">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent">
                      <Check className="w-3.5 h-3.5" />
                    </span>
                  </td>
                  <td className="py-3 pl-4 text-center">
                    {row.candidate ? (
                      <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-accent/10 text-accent">
                        <Check className="w-3.5 h-3.5" />
                      </span>
                    ) : (
                      <span
                        className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-zinc-100 dark:bg-zinc-900 text-zinc-400"
                        title="Hidden from candidates"
                      >
                        <Minus className="w-3.5 h-3.5" />
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Transparent Roadmap Note */}
      <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-zinc-50/70 dark:bg-zinc-900/30 p-5 md:p-6 space-y-3">
        <div className="flex items-center gap-2 text-xs font-bold text-zinc-800 dark:text-zinc-200">
          <ShieldAlert className="w-4 h-4 text-amber-500" />
          Planned Enterprise Hardening
        </div>
        <p className="text-[11px] text-zinc-500 dark:text-zinc-400 leading-relaxed">
          ClearHire enforces the application-level controls listed above and is continuously strengthened. The following enhancements are planned for larger deployments and are not yet enabled:
        </p>
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] text-zinc-600 dark:text-zinc-400">
          {ROADMAP_ITEMS.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-500/70 mt-1.5 flex-shrink-0" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
