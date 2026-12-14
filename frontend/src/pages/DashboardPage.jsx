import React, { useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  CreditCard,
  DollarSign,
  FileText,
  GitCompareArrows,
  RefreshCw,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import StatCard from '../components/StatCard'
import StatusBadge from '../components/StatusBadge'
import { useAsync } from '../hooks/useAsync'
import { dashboardApi } from '../services/api'

const STATUS_COLORS = {
  Matched: '#10b981',
  'Partially Matched': '#0ea5e9',
  Unmatched: '#64748b',
  'Amount Mismatch': '#f59e0b',
  'Vendor Mismatch': '#f97316',
  Duplicate: '#a855f7',
  'Requires Manual Review': '#f43f5e',
}

function fmtMoney(n) {
  return `$${Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export default function DashboardPage() {
  const fetchStats = useCallback(() => dashboardApi.getStats(), [])
  const { data: stats, loading, error, execute: reload } = useAsync(fetchStats, true)

  if (loading && !stats) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Executive Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            Real-time overview of invoice extraction, payment ingestion, and reconciliation accuracy.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => reload()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <Link
            to="/reconciliation"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <GitCompareArrows className="h-4 w-4" />
            Run Reconciliation
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          Failed to load dashboard metrics: {error}
        </div>
      )}

      {stats && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Total Invoices"
              value={stats.total_invoices}
              subtitle={`Total invoiced: ${fmtMoney(stats.total_invoice_amount)}`}
              icon={FileText}
              tone="indigo"
            />
            <StatCard
              title="Total Payments"
              value={stats.total_payments}
              subtitle={`Payment ledger: ${fmtMoney(stats.total_payment_amount)}`}
              icon={CreditCard}
              tone="sky"
            />
            <StatCard
              title="Matched Invoices"
              value={stats.matched_invoices}
              subtitle={`${stats.reconciliation_rate}% match rate · ${stats.partially_matched_invoices} partial`}
              icon={CheckCircle2}
              tone="emerald"
            />
            <StatCard
              title="Unmatched & Mismatched"
              value={stats.unmatched_invoices + stats.mismatched_payments}
              subtitle={`${stats.unmatched_invoices} unmatched · ${stats.mismatched_payments} mismatched · ${stats.duplicate_invoices} dup`}
              icon={AlertTriangle}
              tone="amber"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              title="Total Invoice Amount"
              value={fmtMoney(stats.total_invoice_amount)}
              subtitle="Across all uploaded invoices"
              icon={DollarSign}
              tone="slate"
            />
            <StatCard
              title="Total Reconciled Amount"
              value={fmtMoney(stats.total_reconciled_amount)}
              subtitle="Verified matched & partial settlements"
              icon={TrendingUp}
              tone="emerald"
            />
            <StatCard
              title="Pending Human Review"
              value={stats.requires_review_count}
              subtitle="Uncertain matches or exceptions"
              icon={Clock}
              tone="rose"
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-5">
            {/* Bar Chart: Vendor Invoiced vs Reconciled */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-3">
              <h2 className="text-sm font-semibold text-slate-900">
                Invoiced vs. Reconciled Amount by Vendor
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">Top vendors by total invoiced volume</p>
              <div className="mt-4 h-72">
                {stats.vendor_comparison.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    Upload invoices and run reconciliation to visualize vendor volume.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats.vendor_comparison} margin={{ top: 10, right: 10, left: 0, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="vendor" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => fmtMoney(val)} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="invoiced" name="Invoiced ($)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="reconciled" name="Reconciled ($)" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            {/* Pie Chart: Status Distribution */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
              <h2 className="text-sm font-semibold text-slate-900">Reconciliation Status Mix</h2>
              <p className="mt-0.5 text-xs text-slate-500">Classification across processed invoices</p>
              <div className="mt-4 h-72">
                {stats.status_distribution.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    No reconciliation results yet.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={stats.status_distribution}
                        dataKey="count"
                        nameKey="status"
                        cx="50%"
                        cy="46%"
                        innerRadius={52}
                        outerRadius={84}
                        paddingAngle={2}
                      >
                        {stats.status_distribution.map((entry) => (
                          <Cell
                            key={entry.status}
                            fill={STATUS_COLORS[entry.status] || '#64748b'}
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                    </PieChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </div>

          {/* Recent Activity */}
          <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-900">Recent Processing Activity</h2>
              <Link to="/history" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
                View all history
              </Link>
            </div>
            {stats.recent_activity.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-400">
                No processing activity recorded yet. Start by uploading an invoice or payment batch.
              </div>
            ) : (
              <ul className="divide-y divide-slate-100">
                {stats.recent_activity.map((item) => (
                  <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-sm">
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-slate-800">{item.summary}</p>
                      <p className="mt-0.5 text-xs text-slate-400">
                        {item.event_type} · {new Date(item.created_at).toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge status={item.status} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </div>
  )
}
