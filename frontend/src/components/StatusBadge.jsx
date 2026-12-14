import React from 'react'

const STATUS_STYLES = {
  Matched: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  'Partially Matched': 'bg-sky-50 text-sky-700 ring-sky-600/20',
  Unmatched: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  'Amount Mismatch': 'bg-amber-50 text-amber-800 ring-amber-600/20',
  'Vendor Mismatch': 'bg-orange-50 text-orange-800 ring-orange-600/20',
  Duplicate: 'bg-purple-50 text-purple-700 ring-purple-600/20',
  'Requires Manual Review': 'bg-rose-50 text-rose-700 ring-rose-600/20',
  // Invoice / payment / review statuses
  reconciled: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  verified: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  pending_review: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  duplicate: 'bg-purple-50 text-purple-700 ring-purple-600/20',
  completed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  settled: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  paid: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  pending: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  failed: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  approved: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  rejected: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  auto: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  success: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  warning: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  error: 'bg-rose-50 text-rose-700 ring-rose-600/20',
}

const LABELS = {
  pending_review: 'Pending Review',
  reconciled: 'Reconciled',
  verified: 'Verified',
  duplicate: 'Duplicate',
  auto: 'Auto',
}

export default function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 ring-slate-500/20'
  const label = LABELS[status] || status
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap ${style}`}
    >
      {label}
    </span>
  )
}
