import React, { useState } from 'react'
import { Check, ShieldAlert, X, XCircle } from 'lucide-react'
import { extractErrorMessage, reconciliationApi } from '../services/api'
import StatusBadge from './StatusBadge'

const MATCH_STATUS_OPTIONS = [
  'Matched',
  'Partially Matched',
  'Unmatched',
  'Amount Mismatch',
  'Vendor Mismatch',
  'Duplicate',
  'Requires Manual Review',
]

export default function ReviewMatchModal({ record, onClose, onReviewed }) {
  const [decision, setDecision] = useState('approved')
  const [overrideStatus, setOverrideStatus] = useState('')
  const [reviewedBy, setReviewedBy] = useState('Finance Reviewer')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  if (!record) return null

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const updated = await reconciliationApi.review(record.id, {
        decision,
        match_status: overrideStatus || null,
        reviewed_by: reviewedBy.trim() || 'Finance Reviewer',
        review_notes: notes.trim() || null,
      })
      onReviewed(updated)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex shrink-0 items-center justify-between border-b border-slate-200 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Manual Reconciliation Review &mdash; #{record.invoice_number}
              </h2>
              <p className="text-xs text-slate-500">{record.vendor_name}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex min-h-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 space-y-3.5 overflow-y-auto px-6 py-4">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm sm:grid-cols-4">
              <div>
                <div className="text-xs text-slate-500">Invoice Amount</div>
                <div className="font-semibold tabular-nums">${record.invoice_amount.toFixed(2)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Payment Amount</div>
                <div className="font-semibold tabular-nums">${record.payment_amount.toFixed(2)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Difference</div>
                <div className="font-semibold tabular-nums text-amber-700">
                  ${record.difference_amount.toFixed(2)}
                </div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Current Status</div>
                <div className="mt-0.5">
                  <StatusBadge status={record.match_status} />
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-3">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>AI / Rule Engine Explanation</span>
                {record.match_confidence != null && (
                  <span className="text-indigo-600">Confidence: {record.match_confidence.toFixed(1)}%</span>
                )}
              </div>
              <p className="mt-1.5 text-sm text-slate-800">{record.reason}</p>
              {record.explanation_details?.length > 0 && (
                <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-slate-600">
                  {record.explanation_details.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              )}
              {record.payment_transaction_id && (
                <div className="mt-2.5 rounded-lg bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
                  Linked Payment: <strong>{record.payment_transaction_id}</strong> &middot; Beneficiary:{' '}
                  <strong>{record.payment_vendor_name}</strong>
                  {record.payment_date ? ` · Date: ${record.payment_date}` : ''}
                </div>
              )}
            </div>

            {error && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <div className="grid gap-3.5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Review Decision</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setDecision('approved')}
                    className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition ${
                      decision === 'approved'
                        ? 'border-emerald-600 bg-emerald-50 text-emerald-700'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <Check className="h-4 w-4" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => setDecision('rejected')}
                    className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition ${
                      decision === 'rejected'
                        ? 'border-rose-600 bg-rose-50 text-rose-700'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <XCircle className="h-4 w-4" /> Reject
                  </button>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Classification Override (optional)
                </label>
                <select
                  value={overrideStatus}
                  onChange={(e) => setOverrideStatus(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                >
                  <option value="">Auto based on decision</option>
                  {MATCH_STATUS_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-3.5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Reviewer Name</label>
                <input
                  type="text"
                  required
                  value={reviewedBy}
                  onChange={(e) => setReviewedBy(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Review Notes</label>
                <textarea
                  rows={2}
                  placeholder="Document justification for approval, rejection, or adjustment..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="flex shrink-0 justify-end gap-3 border-t border-slate-200 bg-white px-6 py-3.5">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? 'Submitting...' : 'Submit Review'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
