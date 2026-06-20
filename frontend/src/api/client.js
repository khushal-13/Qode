import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 60000,
})

export const runBacktest = (payload) => api.post('/backtest', payload)
export const runPrebuiltStrategy = (id, params) =>
  api.post(`/prebuilt-strategies/${id}/run`, null, { params })
export const getPrebuiltStrategies = () => api.get('/prebuilt-strategies')
export const triggerDataFetch = (start_date = '2015-01-01') =>
  api.post('/data/fetch', { start_date })
export const getDataFetchStatus = () => api.get('/data/fetch/status')
export const listStocks = (sector) =>
  api.get('/stocks', { params: sector ? { sector } : {} })
export const getSupportedMetrics = () => api.get('/metrics/supported')
export const getBenchmark = (start, end) =>
  api.get('/benchmark', { params: { start, ...(end ? { end } : {}) } })

export default api
