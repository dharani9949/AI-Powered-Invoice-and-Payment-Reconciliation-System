import React, { useEffect, useState } from 'react'
import { Download, FileBarChart2, FileSpreadsheet, FileText } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { extractErrorMessage, reportsApi } from '../services/api'

const REPORT_TYPES = [
  {
    id: 'summary',
    title: 'Reconciliation Summary',
    description: 'Complete overview of all reconciled, partial, unmatched, and discrepant invoices.',
  },
  {
    id: 'matched',
    title: 'Matched Transactions',
    description: 'Verified and auto-reconciled invoices settled in full.',
  },
  {
    id: 'unmatched',
    title: 'Unmatched Invoices',
    description: 'Open invoices with no corresponding payment transaction found.',
  },
  {
    id: 'mismatch',
    title: 'Mismatches & Exceptions',
    description: 'Partial payments, amount discrepancies, vendor mismatches, duplicates, and pending reviews.',
  },
]

export default function ReportsPage() {
  const [selectedType, setSelectedType] = useState('summary')
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    reportsApi
      .preview(selectedType)
      .then((data) => {
        if (active) setPreview(data)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [selectedType])

  const handleDownload = async (reportType, format) => {
    const key = `${reportType}-${format}`
    if (downloading) return
    setDownloading(key)
    setError('')
    try {
      const { blob, filename } = await reportsApi.download(reportType, format)
      const objectUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setDownloading(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Reconciliation Reports</h1>
        <p className="mt-1 text-sm text-slate-500">
          Preview reconciliation segments and export audit-ready CSV, Excel, and PDF reports.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {REPORT_TYPES.map((rep) => {
          const active = selectedType === rep.id
          return (
            <div
              key={rep.id}
              onClick={() => setSelectedType(rep.id)}
              className={`cursor-pointer rounded-xl border p-5 transition ${
                active
                  ? 'border-indigo-600 bg-indigo-50/40 ring-1 ring-indigo-600'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between">
                <FileBarChart2 className={`h-5 w-5 ${active ? 'text-indigo-600' : 'text-slate-400'}`} />
                {active && (
                  <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                    Selected
                  </span>
                )}
              </div>
              <h2 className="mt-3 text-sm font-semibold text-slate-900">{rep.title}</h2>
              <p className="mt-1 text-xs text-slate-500">{rep.description}</p>

              <div className="mt-4 flex flex-wrap gap-2" onClick={(e) => e.stopPropagation()}>
                <button
                  type="button"
                  onClick={() => handleDownload(rep.id, 'csv')}
                  disabled={downloading !== null}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  <Download className="h-3 w-3" /> {downloading === `${rep.id}-csv` ? 'Saving...' : 'CSV'}
                </button>
                <button
                  type="button"
                  onClick={() => handleDownload(rep.id, 'xlsx')}
                  disabled={downloading !== null}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"
                >
                  <FileSpreadsheet className="h-3 w-3" /> {downloading === `${rep.id}-xlsx` ? 'Saving...' : 'Excel'}
                </button>
                <button
                  type="button"
                  onClick={() => handleDownload(rep.id, 'pdf')}
                  disabled={downloading !== null}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                >
                  <FileText className="h-3 w-3" /> {downloading === `${rep.id}-pdf` ? 'Saving...' : 'PDF'}
                </button>
              </div>
            </div>
          )
        })}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Report Live Preview */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Preview: {REPORT_TYPES.find((r) => r.id === selectedType)?.title}
            </h2>
            {preview && (
              <p className="text-xs text-slate-500">
                {preview.count} record(s) · Invoiced: ${preview.total_invoice_amount.toFixed(2)} ·
                Paid: ${preview.total_payment_amount.toFixed(2)}
              </p>
            )}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Vendor</th>
                <th className="px-4 py-3 text-right">Invoice Amt</th>
                <th className="px-4 py-3 text-right">Payment Amt</th>
                <th className="px-4 py-3 text-right">Difference</th>
                <th className="px-4 py-3">Match Status</th>
                <th className="px-4 py-3">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                    Loading report preview...
                  </td>
                </tr>
              ) : !preview || preview.rows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-slate-400">
                    No records match this report category yet.
                  </td>
                </tr>
              ) : (
                preview.rows.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-medium text-slate-900">{r.invoice_number}</td>
                    <td className="px-4 py-3 text-slate-700">{r.vendor_name}</td>
                    <td className="px-4 py-3 text-right tabular-nums">${r.invoice_amount.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">${r.payment_amount.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">${r.difference_amount.toFixed(2)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={r.match_status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{r.reason}</td>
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
