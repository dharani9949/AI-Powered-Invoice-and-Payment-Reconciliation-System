import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import StatusBadge from '../components/StatusBadge'
import StatCard from '../components/StatCard'
import ReviewMatchModal from '../components/ReviewMatchModal'
import ReportsPage from '../pages/ReportsPage'
import App from '../App'
import { reportsApi } from '../services/api'

vi.mock('../services/api', () => ({
  dashboardApi: {
    health: vi.fn().mockResolvedValue({ status: 'healthy' }),
    getStats: vi.fn().mockResolvedValue({
      total_invoices: 5,
      total_payments: 4,
      matched_invoices: 3,
      partially_matched_invoices: 1,
      unmatched_invoices: 1,
      mismatched_payments: 0,
      duplicate_invoices: 0,
      requires_review_count: 1,
      total_invoice_amount: 12500,
      total_payment_amount: 11000,
      total_reconciled_amount: 11000,
      reconciliation_rate: 60,
      status_distribution: [{ status: 'Matched', count: 3 }],
      vendor_comparison: [],
      recent_activity: [],
    }),
    getHistory: vi.fn().mockResolvedValue([]),
  },
  invoicesApi: { list: vi.fn().mockResolvedValue([]) },
  paymentsApi: { list: vi.fn().mockResolvedValue([]) },
  reconciliationApi: { results: vi.fn().mockResolvedValue([]) },
  reportsApi: {
    preview: vi.fn().mockResolvedValue({ count: 0, total_invoice_amount: 0, total_payment_amount: 0, rows: [] }),
    download: vi.fn().mockResolvedValue({ blob: new Blob(['a,b\n'], { type: 'text/csv' }), filename: 'summary.csv' }),
  },
  extractErrorMessage: (e) => e?.message || 'error',
}))

describe('ReconAI Frontend Components', () => {
  it('renders StatusBadge with semantic label', () => {
    render(<StatusBadge status="pending_review" />)
    expect(screen.getByText('Pending Review')).toBeInTheDocument()
  })

  it('renders StatCard metric and title', () => {
    render(<StatCard title="Total Invoices" value={42} subtitle="All uploaded" />)
    expect(screen.getByText('Total Invoices')).toBeInTheDocument()
    expect(screen.getByText('42')).toBeInTheDocument()
  })

  it('renders App shell with navigation links and dashboard heading', async () => {
    render(<App />)
    expect(screen.getByText('ReconAI')).toBeInTheDocument()
    expect(await screen.findByText('Executive Dashboard')).toBeInTheDocument()
    expect(await screen.findByText('$12,500.00')).toBeInTheDocument()
  })

  it('triggers a single blob download request per report download click', async () => {
    const origCreate = URL.createObjectURL
    const origRevoke = URL.revokeObjectURL
    URL.createObjectURL = vi.fn(() => 'blob:test')
    URL.revokeObjectURL = vi.fn()
    try {
      render(<ReportsPage />)
      const csvButtons = await screen.findAllByRole('button', { name: /CSV/i })
      fireEvent.click(csvButtons[0])
      await waitFor(() => expect(reportsApi.download).toHaveBeenCalledTimes(1))
      expect(reportsApi.download).toHaveBeenCalledWith('summary', 'csv')
    } finally {
      URL.createObjectURL = origCreate
      URL.revokeObjectURL = origRevoke
    }
  })

  it('renders Submit Review in a fixed non-scrolling modal footer', () => {
    render(
      <ReviewMatchModal
        record={{
          id: 8,
          invoice_number: 'INV-2026-1007',
          vendor_name: 'Stellar Design Studio',
          invoice_amount: 950,
          payment_amount: 950,
          difference_amount: 0,
          match_status: 'Requires Manual Review',
          match_confidence: 85,
          reason: 'Possible match',
          explanation_details: ['Detail 1', 'Detail 2'],
        }}
        onClose={() => {}}
        onReviewed={() => {}}
      />
    )
    const submitBtn = screen.getByRole('button', { name: /Submit Review/i })
    expect(submitBtn).toBeInTheDocument()
    expect(submitBtn.closest('div')?.className).toContain('shrink-0')
  })
})
