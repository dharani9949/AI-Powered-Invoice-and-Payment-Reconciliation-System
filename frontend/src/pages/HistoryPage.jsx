import React, { useCallback, useEffect, useState } from 'react'
import { History, RefreshCw } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { dashboardApi, extractErrorMessage } from '../services/api'

export default function HistoryPage() {
  const [events, setEvents] = useState([])
  const [eventType, setEventType] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadHistory = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await dashboardApi.getHistory({
        event_type: eventType !== 'all' ? eventType : undefined,
      })
      setEvents(data)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [eventType])

  useEffect(() => {
    loadHistory()
  }, [loadHistory])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Processing History</h1>
          <p className="mt-1 text-sm text-slate-500">
            Immutable audit log of OCR uploads, payment imports, reconciliation runs, and manual reviews.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="all">All Event Types</option>
            <option value="invoice_upload">Invoice Uploads</option>
            <option value="invoice_update">Invoice Updates</option>
            <option value="payment_upload">Payment Uploads</option>
            <option value="reconciliation_run">Reconciliation Runs</option>
            <option value="manual_review">Manual Reviews</option>
            <option value="report_export">Report Exports</option>
          </select>
          <button
            type="button"
            onClick={loadHistory}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Event Type</th>
                <th className="px-4 py-3">File / Entity</th>
                <th className="px-4 py-3">Summary</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                    Loading processing history...
                  </td>
                </tr>
              ) : events.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-12 text-center">
                    <History className="mx-auto h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-sm font-medium text-slate-600">No history events yet</p>
                  </td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap tabular-nums">
                      {new Date(ev.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{ev.event_type}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {ev.filename || (ev.entity_id ? `${ev.entity_type} #${ev.entity_id}` : '—')}
                    </td>
                    <td className="px-4 py-3 text-slate-800">{ev.summary}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={ev.status} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
