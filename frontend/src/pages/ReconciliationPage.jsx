import React, { useCallback, useEffect, useState } from 'react'
import {
  ArrowUpDown,
  CheckCircle2,
  GitCompareArrows,
  Search,
  SlidersHorizontal,
} from 'lucide-react'
import ReviewMatchModal from '../components/ReviewMatchModal'
import StatusBadge from '../components/StatusBadge'
import { extractErrorMessage, reconciliationApi } from '../services/api'

const STATUS_FILTERS = [
  'all',
  'Matched',
  'Partially Matched',
  'Unmatched',
  'Amount Mismatch',
  'Vendor Mismatch',
  'Duplicate',
  'Requires Manual Review',
]

export default function ReconciliationPage() {
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [reviewFilter, setReviewFilter] = useState('all')
  const [sortBy, setSortBy] = useState('created_at')
  const [sortOrder, setSortOrder] = useState('desc')
  const [showRules, setShowRules] = useState(false)
  const [rules, setRules] = useState({
    vendor_fuzzy_threshold: 80,
    amount_tolerance: 0.01,
    partial_payment_min_ratio: 0.05,
    date_window_days: 60,
  })
  const [banner, setBanner] = useState(null)
  const [reviewTarget, setReviewTarget] = useState(null)

  const loadResults = useCallback(async () => {
    setLoading(true)
    try {
      const data = await reconciliationApi.results({
        match_status: statusFilter !== 'all' ? statusFilter : undefined,
        review_status: reviewFilter !== 'all' ? reviewFilter : undefined,
        search: search || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
      })
      setResults(data)
    } catch (err) {
      setBanner({ type: 'error', text: extractErrorMessage(err) })
    } finally {
      setLoading(false)
    }
  }, [statusFilter, reviewFilter, search, sortBy, sortOrder])

  useEffect(() => {
    loadResults()
  }, [loadResults])

  const handleRun = async () => {
    setRunning(true)
    setBanner(null)
    try {
      const summary = await reconciliationApi.run({
        vendor_fuzzy_threshold: Number(rules.vendor_fuzzy_threshold),
        amount_tolerance: Number(rules.amount_tolerance),
        partial_payment_min_ratio: Number(rules.partial_payment_min_ratio),
        date_window_days: Number(rules.date_window_days),
      })
      setBanner({
        type: 'success',
        text: `Reconciliation run ${summary.run_id} completed: ${summary.total_invoices_processed} invoices evaluated ($${summary.total_reconciled_amount.toFixed(2)} reconciled).`,
      })
      await loadResults()
    } catch (err) {
      setBanner({ type: 'error', text: extractErrorMessage(err) })
    } finally {
      setRunning(false)
    }
  }

  const toggleSort = (col) => {
    if (sortBy === col) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(col)
      setSortOrder('asc')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            AI Reconciliation Engine
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Compare invoices and payments with configurable matching thresholds, transparent reasoning, and manual review.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setShowRules((v) => !v)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <SlidersHorizontal className="h-4 w-4" />
            Matching Rules
          </button>
          <button
            type="button"
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs hover:bg-indigo-700 disabled:opacity-50"
          >
            <GitCompareArrows className={`h-4 w-4 ${running ? 'animate-spin' : ''}`} />
            {running ? 'Reconciling...' : 'Run Reconciliation'}
          </button>
        </div>
      </div>

      {showRules && (
        <div className="grid gap-4 rounded-xl border border-indigo-100 bg-indigo-50/40 p-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Vendor Fuzzy Threshold (%)
            </label>
            <input
              type="number"
              min="40"
              max="100"
              step="1"
              value={rules.vendor_fuzzy_threshold}
              onChange={(e) => setRules({ ...rules, vendor_fuzzy_threshold: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Amount Tolerance ($)
            </label>
            <input
              type="number"
              min="0"
              step="0.01"
              value={rules.amount_tolerance}
              onChange={(e) => setRules({ ...rules, amount_tolerance: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Min Partial Payment Ratio
            </label>
            <input
              type="number"
              min="0.01"
              max="0.99"
              step="0.01"
              value={rules.partial_payment_min_ratio}
              onChange={(e) => setRules({ ...rules, partial_payment_min_ratio: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Payment Date Window (days)
            </label>
            <input
              type="number"
              min="1"
              max="365"
              value={rules.date_window_days}
              onChange={(e) => setRules({ ...rules, date_window_days: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
        </div>
      )}

      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            banner.type === 'error'
              ? 'border-rose-200 bg-rose-50 text-rose-700'
              : 'border-emerald-200 bg-emerald-50 text-emerald-700'
          }`}
        >
          {banner.text}
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search invoice #, vendor, reason..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white py-2 pr-3 pl-9 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            {STATUS_FILTERS.map((s) => (
              <option key={s} value={s}>
                {s === 'all' ? 'All Match Statuses' : s}
              </option>
            ))}
          </select>
          <select
            value={reviewFilter}
            onChange={(e) => setReviewFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="all">All Review States</option>
            <option value="pending_review">Needs Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="auto">Auto-Reconciled</option>
          </select>
        </div>
      </div>

      {/* Results Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="py-2.5 pr-2.5 pl-4">
                  <button
                    type="button"
                    onClick={() => toggleSort('invoice_number')}
                    className="inline-flex items-center gap-1 whitespace-nowrap hover:text-slate-800"
                  >
                    Invoice # <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-2.5 py-2.5">
                  <button
                    type="button"
                    onClick={() => toggleSort('vendor_name')}
                    className="inline-flex items-center gap-1 whitespace-nowrap hover:text-slate-800"
                  >
                    Vendor <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-2.5 py-2.5 text-right">
                  <button
                    type="button"
                    onClick={() => toggleSort('invoice_amount')}
                    className="inline-flex items-center gap-1 whitespace-nowrap hover:text-slate-800"
                  >
                    Invoice <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-2.5 py-2.5 text-right whitespace-nowrap">Paid</th>
                <th className="px-2.5 py-2.5 text-right">
                  <button
                    type="button"
                    onClick={() => toggleSort('difference_amount')}
                    className="inline-flex items-center gap-1 whitespace-nowrap hover:text-slate-800"
                  >
                    Diff <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-2.5 py-2.5 whitespace-nowrap">Status</th>
                <th className="px-2.5 py-2.5 whitespace-nowrap">Conf.</th>
                <th className="px-2.5 py-2.5">Reason &amp; Action</th>
                <th className="sticky right-0 bg-slate-50 py-2.5 pr-4 pl-2.5 text-right whitespace-nowrap shadow-[-6px_0_10px_-6px_rgba(15,23,42,0.08)]">
                  Review
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-slate-400">
                    Loading reconciliation results...
                  </td>
                </tr>
              ) : results.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center">
                    <GitCompareArrows className="mx-auto h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-sm font-medium text-slate-600">No reconciliation results yet</p>
                    <p className="text-xs text-slate-400">
                      Click &ldquo;Run Reconciliation&rdquo; once you have uploaded invoices and payments.
                    </p>
                  </td>
                </tr>
              ) : (
                results.map((r) => (
                  <tr key={r.id} className="group align-top hover:bg-slate-50/80">
                    <td className="py-2.5 pr-2.5 pl-4 text-xs font-medium text-slate-900">
                      <div className="whitespace-nowrap">{r.invoice_number}</div>
                      {r.payment_transaction_id && (
                        <div className="font-mono text-[11px] text-slate-400">
                          {r.payment_transaction_id}
                        </div>
                      )}
                    </td>
                    <td className="px-2.5 py-2.5 text-xs text-slate-700">{r.vendor_name}</td>
                    <td className="px-2.5 py-2.5 text-right text-xs font-medium whitespace-nowrap text-slate-900 tabular-nums">
                      ${r.invoice_amount.toFixed(2)}
                    </td>
                    <td className="px-2.5 py-2.5 text-right text-xs font-medium whitespace-nowrap text-slate-900 tabular-nums">
                      ${r.payment_amount.toFixed(2)}
                    </td>
                    <td
                      className={`px-2.5 py-2.5 text-right text-xs font-semibold whitespace-nowrap tabular-nums ${
                        Math.abs(r.difference_amount) > 0.01 ? 'text-amber-700' : 'text-emerald-700'
                      }`}
                    >
                      ${r.difference_amount.toFixed(2)}
                    </td>
                    <td className="px-2.5 py-2.5">
                      <StatusBadge status={r.match_status} />
                      <div className="mt-1">
                        <StatusBadge status={r.review_status} />
                      </div>
                    </td>
                    <td className="px-2.5 py-2.5 text-xs whitespace-nowrap text-slate-600 tabular-nums">
                      {r.match_confidence != null ? `${r.match_confidence.toFixed(1)}%` : 'N/A'}
                    </td>
                    <td className="min-w-[150px] px-2.5 py-2.5 text-xs text-slate-600">
                      <p className="font-medium text-slate-800">{r.reason}</p>
                      <p className="mt-1 text-indigo-700">{r.recommended_action}</p>
                    </td>
                    <td className="sticky right-0 bg-white py-2.5 pr-4 pl-2.5 text-right whitespace-nowrap shadow-[-6px_0_10px_-6px_rgba(15,23,42,0.08)] group-hover:bg-slate-50">
                      <button
                        type="button"
                        onClick={() => setReviewTarget(r)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-indigo-600" />
                        Review
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <ReviewMatchModal
        record={reviewTarget}
        onClose={() => setReviewTarget(null)}
        onReviewed={() => {
          setReviewTarget(null)
          setBanner({ type: 'success', text: 'Manual review decision saved.' })
          loadResults()
        }}
      />
    </div>
  )
}
