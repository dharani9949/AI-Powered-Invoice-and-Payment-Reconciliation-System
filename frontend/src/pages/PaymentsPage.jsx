import React, { useCallback, useEffect, useState } from 'react'
import { AlertCircle, CreditCard, Search, Trash2, UploadCloud } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { extractErrorMessage, paymentsApi } from '../services/api'

export default function PaymentsPage() {
  const [payments, setPayments] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [uploadSummary, setUploadSummary] = useState(null)
  const [error, setError] = useState('')

  const loadPayments = useCallback(async () => {
    setLoading(true)
    try {
      const data = await paymentsApi.list({
        search: search || undefined,
        payment_status: statusFilter !== 'all' ? statusFilter : undefined,
      })
      setPayments(data)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [search, statusFilter])

  useEffect(() => {
    loadPayments()
  }, [loadPayments])

  const handleUpload = async (file) => {
    if (!file) return
    setUploading(true)
    setError('')
    setUploadSummary(null)
    setProgress(0)
    try {
      const res = await paymentsApi.upload(file, (evt) => {
        if (evt.total) setProgress(Math.round((evt.loaded / evt.total) * 100))
      })
      setUploadSummary(res)
      await loadPayments()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setUploading(false)
      setProgress(0)
    }
  }

  const handleDelete = async (p) => {
    if (!window.confirm(`Delete payment transaction ${p.transaction_id}?`)) return
    try {
      await paymentsApi.remove(p.id)
      await loadPayments()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Payment Ledger Management</h1>
        <p className="mt-1 text-sm text-slate-500">
          Import bank or ERP payment records via CSV or Excel (.xlsx/.xls) with row-level validation.
        </p>
      </div>

      <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-white p-8 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-sky-50 text-sky-600">
          <UploadCloud className="h-6 w-6" />
        </div>
        <p className="mt-3 text-sm font-semibold text-slate-800">
          Click to upload payment file (CSV, XLSX, XLS)
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Expected columns: transaction_id, payment_date, vendor_name, invoice_reference, transaction_amount, payment_status
        </p>
        <input
          type="file"
          accept=".csv,.xlsx,.xls"
          className="hidden"
          disabled={uploading}
          onChange={(e) => {
            handleUpload(e.target.files?.[0])
            e.target.value = ''
          }}
        />
        {uploading && (
          <div className="mt-4 w-full max-w-xs">
            <div className="h-2 overflow-hidden rounded-full bg-slate-200">
              <div className="h-full bg-sky-600 transition-all" style={{ width: `${progress}%` }} />
            </div>
            <p className="mt-1 text-xs text-sky-600">Validating &amp; importing... {progress}%</p>
          </div>
        )}
      </label>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {uploadSummary && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm font-semibold text-slate-900">
              Batch Summary: {uploadSummary.filename}
            </div>
            <div className="text-xs text-slate-600">
              Imported: <strong className="text-emerald-700">{uploadSummary.imported_count}</strong> ·
              Duplicates Skipped: <strong>{uploadSummary.skipped_count}</strong> ·
              Validation Issues: <strong className="text-amber-700">{uploadSummary.error_count}</strong>
            </div>
          </div>
          {uploadSummary.errors?.length > 0 && (
            <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertCircle className="h-4 w-4" /> Row Validation Warnings / Errors
              </div>
              <ul className="mt-1.5 max-h-32 list-disc space-y-0.5 overflow-y-auto pl-5">
                {uploadSummary.errors.map((e, idx) => (
                  <li key={idx}>
                    Row {e.row_number} {e.transaction_id ? `(${e.transaction_id})` : ''}: {e.error}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search transaction ID, vendor, invoice ref..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white py-2 pr-3 pl-9 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="all">All Payment Statuses</option>
          <option value="completed">Completed</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Transaction ID</th>
                <th className="px-4 py-3">Payment Date</th>
                <th className="px-4 py-3">Vendor / Beneficiary</th>
                <th className="px-4 py-3">Invoice Reference</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                    Loading payments...
                  </td>
                </tr>
              ) : payments.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center">
                    <CreditCard className="mx-auto h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-sm font-medium text-slate-600">No payment records imported</p>
                    <p className="text-xs text-slate-400">Upload a CSV or Excel payment ledger above.</p>
                  </td>
                </tr>
              ) : (
                payments.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-800">
                      {p.transaction_id}
                    </td>
                    <td className="px-4 py-3 text-slate-600 tabular-nums">{p.payment_date || '—'}</td>
                    <td className="px-4 py-3 text-slate-800">{p.vendor_name}</td>
                    <td className="px-4 py-3 text-slate-600">{p.invoice_reference || '—'}</td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900 tabular-nums">
                      {p.currency} {p.transaction_amount.toFixed(2)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={p.payment_status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDelete(p)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        aria-label="Delete payment"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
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
