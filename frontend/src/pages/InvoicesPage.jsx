import React, { useCallback, useEffect, useState } from 'react'
import { Edit3, FileText, Search, Trash2, UploadCloud } from 'lucide-react'
import InvoiceEditModal from '../components/InvoiceEditModal'
import StatusBadge from '../components/StatusBadge'
import { extractErrorMessage, invoicesApi } from '../services/api'

export default function InvoicesPage() {
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [banner, setBanner] = useState(null)
  const [selectedInvoice, setSelectedInvoice] = useState(null)

  const loadInvoices = useCallback(async () => {
    setLoading(true)
    try {
      const data = await invoicesApi.list({
        search: search || undefined,
        status: statusFilter !== 'all' ? statusFilter : undefined,
      })
      setInvoices(data)
    } catch (err) {
      setBanner({ type: 'error', text: extractErrorMessage(err) })
    } finally {
      setLoading(false)
    }
  }, [search, statusFilter])

  useEffect(() => {
    loadInvoices()
  }, [loadInvoices])

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || [])
    if (!files.length) return
    setUploading(true)
    setBanner(null)
    let latestPreview = null
    let successCount = 0

    for (const file of files) {
      setUploadProgress(0)
      try {
        const res = await invoicesApi.upload(file, (evt) => {
          if (evt.total) {
            setUploadProgress(Math.round((evt.loaded / evt.total) * 100))
          }
        })
        latestPreview = res
        successCount += 1
      } catch (err) {
        setBanner({ type: 'error', text: `Upload failed for ${file.name}: ${extractErrorMessage(err)}` })
      }
    }

    setUploading(false)
    setUploadProgress(0)
    await loadInvoices()

    if (successCount > 0) {
      setBanner({
        type: 'success',
        text: `Processed ${successCount} invoice(s) with OCR. Review and verify extracted fields below.`,
      })
      if (files.length === 1 && latestPreview?.invoice) {
        setSelectedInvoice(latestPreview.invoice)
      }
    }
  }

  const handleDelete = async (inv) => {
    if (!window.confirm(`Delete invoice #${inv.invoice_number} (${inv.original_filename})?`)) return
    try {
      await invoicesApi.remove(inv.id)
      setBanner({ type: 'success', text: `Deleted invoice #${inv.invoice_number}.` })
      await loadInvoices()
    } catch (err) {
      setBanner({ type: 'error', text: extractErrorMessage(err) })
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Invoice Management &amp; OCR</h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload PDF, JPG, or PNG invoices. OCR extracts fields automatically for human verification.
        </p>
      </div>

      {/* Upload Dropzone */}
      <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-white p-8 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
          <UploadCloud className="h-6 w-6" />
        </div>
        <p className="mt-3 text-sm font-semibold text-slate-800">
          Click to upload invoice documents (PDF, JPG, PNG)
        </p>
        <p className="mt-1 text-xs text-slate-500">Max 15 MB per file · Supports single or multi-file selection</p>
        <input
          type="file"
          multiple
          accept=".pdf,.jpg,.jpeg,.png"
          className="hidden"
          disabled={uploading}
          onChange={(e) => {
            handleFiles(e.target.files)
            e.target.value = ''
          }}
        />
        {uploading && (
          <div className="mt-4 w-full max-w-xs">
            <div className="h-2 overflow-hidden rounded-full bg-slate-200">
              <div
                className="h-full bg-indigo-600 transition-all"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
            <p className="mt-1 text-xs text-indigo-600">Running OCR extraction... {uploadProgress}%</p>
          </div>
        )}
      </label>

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

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search invoice #, vendor, filename..."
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
          <option value="all">All Statuses</option>
          <option value="pending_review">Pending Review</option>
          <option value="verified">Verified</option>
          <option value="reconciled">Reconciled</option>
          <option value="duplicate">Duplicate</option>
        </select>
      </div>

      {/* Invoices Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Vendor</th>
                <th className="px-4 py-3">Invoice Date</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3 text-right">Total</th>
                <th className="px-4 py-3 text-right">Tax</th>
                <th className="px-4 py-3">OCR Conf.</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-slate-400">
                    Loading invoices...
                  </td>
                </tr>
              ) : invoices.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center">
                    <FileText className="mx-auto h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-sm font-medium text-slate-600">No invoices uploaded yet</p>
                    <p className="text-xs text-slate-400">Upload a PDF, PNG, or JPG invoice above to begin.</p>
                  </td>
                </tr>
              ) : (
                invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-medium text-slate-900">
                      <div>{inv.invoice_number}</div>
                      <div className="text-xs font-normal text-slate-400">{inv.original_filename}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{inv.vendor_name}</td>
                    <td className="px-4 py-3 text-slate-600 tabular-nums">{inv.invoice_date || '—'}</td>
                    <td className="px-4 py-3 text-slate-600 tabular-nums">{inv.due_date || '—'}</td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900 tabular-nums">
                      {inv.currency} {inv.total_amount.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-500 tabular-nums">
                      {Number(inv.tax_amount || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 tabular-nums">
                      {inv.ocr_confidence != null ? `${inv.ocr_confidence.toFixed(0)}%` : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={inv.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setSelectedInvoice(inv)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <Edit3 className="inline h-3.5 w-3.5 mr-1" />
                          Verify
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(inv)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          aria-label="Delete invoice"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <InvoiceEditModal
        invoice={selectedInvoice}
        onClose={() => setSelectedInvoice(null)}
        onSaved={() => {
          setSelectedInvoice(null)
          setBanner({ type: 'success', text: 'Invoice verified and saved.' })
          loadInvoices()
        }}
      />
    </div>
  )
}
