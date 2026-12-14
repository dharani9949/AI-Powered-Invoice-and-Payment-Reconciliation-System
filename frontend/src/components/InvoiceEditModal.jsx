import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, FileText, X } from 'lucide-react'
import { extractErrorMessage, invoicesApi } from '../services/api'

export default function InvoiceEditModal({ invoice, onClose, onSaved }) {
  const [form, setForm] = useState({
    invoice_number: '',
    vendor_name: '',
    invoice_date: '',
    due_date: '',
    total_amount: '',
    tax_amount: '',
    currency: 'USD',
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [showRawText, setShowRawText] = useState(false)

  useEffect(() => {
    if (!invoice) return
    setForm({
      invoice_number: invoice.invoice_number || '',
      vendor_name: invoice.vendor_name || '',
      invoice_date: invoice.invoice_date || '',
      due_date: invoice.due_date || '',
      total_amount: invoice.total_amount ?? '',
      tax_amount: invoice.tax_amount ?? 0,
      currency: invoice.currency || 'USD',
    })
    setError('')
  }, [invoice])

  if (!invoice) return null

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.invoice_number.trim() || !form.vendor_name.trim()) {
      setError('Invoice number and vendor name are required.')
      return
    }
    const totalNum = Number(form.total_amount)
    const taxNum = Number(form.tax_amount || 0)
    if (Number.isNaN(totalNum) || totalNum < 0) {
      setError('Total amount must be a valid non-negative number.')
      return
    }
    if (form.invoice_date && form.due_date && form.due_date < form.invoice_date) {
      setError('Due date cannot be earlier than invoice date.')
      return
    }

    setSaving(true)
    setError('')
    try {
      const updated = await invoicesApi.update(invoice.id, {
        invoice_number: form.invoice_number.trim(),
        vendor_name: form.vendor_name.trim(),
        invoice_date: form.invoice_date || null,
        due_date: form.due_date || null,
        total_amount: totalNum,
        tax_amount: taxNum,
        currency: form.currency.trim().toUpperCase(),
        is_verified: true,
      })
      onSaved(updated)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const fileUrl = invoicesApi.fileUrl(invoice.id)
  const isPdf = invoice.file_type === 'pdf'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Verify &amp; Edit Extracted Invoice
              </h2>
              <p className="text-xs text-slate-500">
                {invoice.original_filename} &middot; Engine: {invoice.ocr_engine || 'OCR'} (
                {invoice.ocr_confidence != null ? `${invoice.ocr_confidence.toFixed(1)}% conf.` : 'N/A'})
              </p>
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

        <div className="grid flex-1 gap-6 overflow-y-auto p-6 lg:grid-cols-2">
          {/* Left: Document Preview & Raw OCR Text */}
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Document Preview
              </span>
              <button
                type="button"
                onClick={() => setShowRawText((v) => !v)}
                className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
              >
                {showRawText ? 'Show Document' : 'View Raw OCR Text'}
              </button>
            </div>
            <div className="h-80 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 lg:h-[420px]">
              {showRawText ? (
                <pre className="h-full overflow-auto p-4 font-mono text-xs whitespace-pre-wrap text-slate-700">
                  {invoice.ocr_raw_text || 'No OCR text extracted.'}
                </pre>
              ) : isPdf ? (
                <iframe title="Invoice PDF preview" src={fileUrl} className="h-full w-full" />
              ) : (
                <img
                  src={fileUrl}
                  alt={invoice.original_filename}
                  className="h-full w-full object-contain"
                />
              )}
            </div>
          </div>

          {/* Right: Editable Fields */}
          <form onSubmit={handleSubmit} className="flex flex-col justify-between gap-4">
            <div className="space-y-4">
              {invoice.extraction_warnings?.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  <div className="flex items-center gap-2 font-semibold">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    OCR Validation Notes
                  </div>
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-5">
                    {invoice.extraction_warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
                  {error}
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Invoice Number *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.invoice_number}
                    onChange={(e) => setForm({ ...form, invoice_number: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Currency *
                  </label>
                  <select
                    value={form.currency}
                    onChange={(e) => setForm({ ...form, currency: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  >
                    {['USD', 'EUR', 'GBP', 'INR', 'CAD', 'AUD', 'JPY', 'SGD', 'CHF'].map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Vendor Name *
                </label>
                <input
                  type="text"
                  required
                  value={form.vendor_name}
                  onChange={(e) => setForm({ ...form, vendor_name: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Invoice Date
                  </label>
                  <input
                    type="date"
                    value={form.invoice_date}
                    onChange={(e) => setForm({ ...form, invoice_date: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Due Date
                  </label>
                  <input
                    type="date"
                    value={form.due_date}
                    onChange={(e) => setForm({ ...form, due_date: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Total Amount *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    value={form.total_amount}
                    onChange={(e) => setForm({ ...form, total_amount: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Tax Amount
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={form.tax_amount}
                    onChange={(e) => setForm({ ...form, tax_amount: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-4">
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                {saving ? 'Saving...' : 'Verify & Save'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
