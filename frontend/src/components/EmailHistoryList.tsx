import { Mail, RotateCcw } from 'lucide-react'

export interface EmailHistoryItem {
  id: number
  candidate_id: number
  recipient_email: string
  subject: string
  template_type: string
  status: string
  error_message: string | null
  attempt_count: number
  created_at: string
  sent_at: string | null
  delivered_at: string | null
}

interface EmailHistoryListProps {
  title?: string
  items: EmailHistoryItem[]
  onRetry?: (emailId: number) => void
  retryingId?: number | null
}

function statusClasses(status: string) {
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

export default function EmailHistoryList({
  title = 'Email History',
  items,
  onRetry,
  retryingId,
}: EmailHistoryListProps) {
  return (
    <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4 text-left">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
          <Mail className="w-4 h-4 text-primary" />
          {title} ({items.length})
        </h3>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-zinc-400 italic">No emails sent yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left min-w-[580px]">
            <thead>
              <tr className="border-b border-gray-100 dark:border-zinc-900 text-zinc-400 text-[10px] uppercase tracking-wider">
                <th className="py-2 pr-3">Recipient</th>
                <th className="py-2 px-2">Subject</th>
                <th className="py-2 px-2">Template</th>
                <th className="py-2 px-2 text-center">Status</th>
                <th className="py-2 px-2">Timestamp</th>
                <th className="py-2 pl-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50 dark:divide-zinc-900/60">
              {items.map((item) => (
                <tr key={item.id} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20">
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-zinc-700 dark:text-zinc-300">
                    {item.recipient_email}
                  </td>
                  <td className="py-2.5 px-2 max-w-[200px]">
                    <div className="truncate font-semibold text-zinc-800 dark:text-zinc-200" title={item.subject}>
                      {item.subject}
                    </div>
                    {item.error_message && (
                      <div className="text-[10px] text-red-500 truncate" title={item.error_message}>
                        {item.error_message}
                      </div>
                    )}
                  </td>
                  <td className="py-2.5 px-2 text-[10px] capitalize text-zinc-500 whitespace-nowrap">
                    {item.template_type.replace(/_/g, ' ')}
                  </td>
                  <td className="py-2.5 px-2 text-center">
                    <span className={`inline-flex px-2 py-0.5 rounded-full text-[9px] font-bold uppercase border ${statusClasses(item.status)}`}>
                      {item.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-2 text-[10px] text-zinc-400 whitespace-nowrap">
                    {new Date(item.delivered_at || item.sent_at || item.created_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 pl-2 text-right">
                    {item.status === 'failed' && onRetry ? (
                      <button
                        type="button"
                        onClick={() => onRetry(item.id)}
                        disabled={retryingId === item.id}
                        className="inline-flex items-center gap-1 text-[10px] font-bold text-amber-500 hover:underline cursor-pointer disabled:opacity-50"
                      >
                        <RotateCcw className="w-3 h-3" />
                        {retryingId === item.id ? 'Retrying...' : 'Retry'}
                      </button>
                    ) : (
                      <span className="text-zinc-400 text-[10px]">—</span>
                    )}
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
