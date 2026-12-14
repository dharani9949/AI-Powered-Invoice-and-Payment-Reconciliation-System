import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 60000,
})

export function extractErrorMessage(err) {
  if (err?.response?.data?.detail) {
    const detail = err.response.data.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail.map((d) => `${d.loc?.slice(-1)[0] || 'field'}: ${d.msg}`).join('; ')
    }
  }
  return err?.message || 'An unexpected error occurred.'
}

export const dashboardApi = {
  getStats: () => apiClient.get('/api/dashboard/stats').then((r) => r.data),
  getHistory: (params = {}) => apiClient.get('/api/history', { params }).then((r) => r.data),
  health: () => apiClient.get('/api/health').then((r) => r.data),
}

export const invoicesApi = {
  list: (params = {}) => apiClient.get('/api/invoices', { params }).then((r) => r.data),
  get: (id) => apiClient.get(`/api/invoices/${id}`).then((r) => r.data),
  fileUrl: (id) => `${API_BASE}/api/invoices/${id}/file`,
  upload: (file, onUploadProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    return apiClient
      .post('/api/invoices/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
      })
      .then((r) => r.data)
  },
  update: (id, payload) => apiClient.put(`/api/invoices/${id}`, payload).then((r) => r.data),
  remove: (id) => apiClient.delete(`/api/invoices/${id}`).then((r) => r.data),
}

export const paymentsApi = {
  list: (params = {}) => apiClient.get('/api/payments', { params }).then((r) => r.data),
  upload: (file, onUploadProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    return apiClient
      .post('/api/payments/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
      })
      .then((r) => r.data)
  },
  remove: (id) => apiClient.delete(`/api/payments/${id}`).then((r) => r.data),
}

export const reconciliationApi = {
  run: (rules) => apiClient.post('/api/reconciliation/run', rules ? { rules } : {}).then((r) => r.data),
  results: (params = {}) => apiClient.get('/api/reconciliation/results', { params }).then((r) => r.data),
  review: (id, payload) =>
    apiClient.post(`/api/reconciliation/results/${id}/review`, payload).then((r) => r.data),
}

export const reportsApi = {
  preview: (reportType = 'summary') =>
    apiClient.get('/api/reports/preview', { params: { report_type: reportType } }).then((r) => r.data),
  downloadUrl: (reportType, format) =>
    `${API_BASE}/api/reports/download?report_type=${encodeURIComponent(reportType)}&format=${encodeURIComponent(format)}`,
  download: async (reportType, format) => {
    const response = await apiClient.get('/api/reports/download', {
      params: { report_type: reportType, format },
      responseType: 'blob',
    })
    const disposition = response.headers?.['content-disposition'] || ''
    const match = disposition.match(/filename="?([^"]+)"?/i)
    const filename = match?.[1] || `reconciliation_${reportType}.${format}`
    return { blob: response.data, filename }
  },
}
