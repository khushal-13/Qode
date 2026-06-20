import { useState, useEffect } from 'react'
import { runBacktest, getSupportedMetrics } from '../api/client'

const FREQUENCIES = ['monthly', 'quarterly', 'semi-annual', 'yearly']
const SIZING_METHODS = ['equal', 'market_cap', 'metric']

const defaultForm = {
  start_date: '2018-01-01',
  end_date: '2023-12-31',
  frequency: 'quarterly',
  portfolio_size: 20,
  sizing_method: 'equal',
  sizing_metric: 'roce',
  initial_capital: 1000000,
  min_market_cap_cr: '',
  max_market_cap_cr: '',
  min_roce: '',
  min_roe: '',
  require_positive_pat: true,
  ranking_criteria: [{ metric: 'roce', ascending: false }],
}

export default function BacktestForm({ onResults, onLoading, onError }) {
  const [form, setForm] = useState(defaultForm)
  const [metrics, setMetrics] = useState([])

  useEffect(() => {
    getSupportedMetrics().then(r => setMetrics(r.data)).catch(() => {})
  }, [])

  const set = (field, value) => setForm(f => ({ ...f, [field]: value }))

  const addRankingCriteria = () =>
    setForm(f => ({
      ...f,
      ranking_criteria: [...f.ranking_criteria, { metric: 'roe', ascending: false }],
    }))

  const removeRankingCriteria = (i) =>
    setForm(f => ({
      ...f,
      ranking_criteria: f.ranking_criteria.filter((_, idx) => idx !== i),
    }))

  const updateRanking = (i, field, value) =>
    setForm(f => ({
      ...f,
      ranking_criteria: f.ranking_criteria.map((c, idx) =>
        idx === i ? { ...c, [field]: value } : c
      ),
    }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    onLoading(true)
    onError(null)
    onResults(null)
    try {
      const payload = {
        ...form,
        portfolio_size: Number(form.portfolio_size),
        initial_capital: Number(form.initial_capital),
        min_market_cap_cr: form.min_market_cap_cr !== '' ? Number(form.min_market_cap_cr) : null,
        max_market_cap_cr: form.max_market_cap_cr !== '' ? Number(form.max_market_cap_cr) : null,
        min_roce: form.min_roce !== '' ? Number(form.min_roce) / 100 : null,
        min_roe: form.min_roe !== '' ? Number(form.min_roe) / 100 : null,
        sizing_metric: form.sizing_method === 'metric' ? form.sizing_metric : null,
      }
      const res = await runBacktest(payload)
      onResults(res.data)
    } catch (err) {
      onError(err?.response?.data?.detail || err.message)
    } finally {
      onLoading(false)
    }
  }

  const inputCls = 'w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500'
  const labelCls = 'block text-xs text-gray-400 mb-1'
  const sectionCls = 'bg-gray-900 rounded-xl p-4 border border-gray-800'

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Dates & Frequency */}
      <div className={sectionCls}>
        <h3 className="text-sm font-semibold text-gray-200 mb-3">Date Range & Frequency</h3>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={labelCls}>Start Date</label>
            <input type="date" className={inputCls} value={form.start_date}
              onChange={e => set('start_date', e.target.value)} required />
          </div>
          <div>
            <label className={labelCls}>End Date</label>
            <input type="date" className={inputCls} value={form.end_date}
              onChange={e => set('end_date', e.target.value)} required />
          </div>
        </div>
        <div className="mt-3">
          <label className={labelCls}>Rebalance Frequency</label>
          <select className={inputCls} value={form.frequency}
            onChange={e => set('frequency', e.target.value)}>
            {FREQUENCIES.map(f => <option key={f} value={f}>{f}</option>)}
          </select>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-3">
          <div>
            <label className={labelCls}>Portfolio Size</label>
            <input type="number" min={1} max={100} className={inputCls}
              value={form.portfolio_size}
              onChange={e => set('portfolio_size', e.target.value)} />
          </div>
          <div>
            <label className={labelCls}>Initial Capital (₹)</label>
            <input type="number" min={1} className={inputCls}
              value={form.initial_capital}
              onChange={e => set('initial_capital', e.target.value)} />
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className={sectionCls}>
        <h3 className="text-sm font-semibold text-gray-200 mb-3">Filters</h3>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={labelCls}>Min Market Cap (₹ Cr)</label>
            <input type="number" className={inputCls} placeholder="e.g. 1000"
              value={form.min_market_cap_cr}
              onChange={e => set('min_market_cap_cr', e.target.value)} />
          </div>
          <div>
            <label className={labelCls}>Max Market Cap (₹ Cr)</label>
            <input type="number" className={inputCls} placeholder="e.g. 100000"
              value={form.max_market_cap_cr}
              onChange={e => set('max_market_cap_cr', e.target.value)} />
          </div>
          <div>
            <label className={labelCls}>Min ROCE (%)</label>
            <input type="number" className={inputCls} placeholder="e.g. 15"
              value={form.min_roce}
              onChange={e => set('min_roce', e.target.value)} />
          </div>
          <div>
            <label className={labelCls}>Min ROE (%)</label>
            <input type="number" className={inputCls} placeholder="e.g. 10"
              value={form.min_roe}
              onChange={e => set('min_roe', e.target.value)} />
          </div>
        </div>
        <label className="flex items-center gap-2 mt-3 cursor-pointer">
          <input type="checkbox" checked={form.require_positive_pat}
            onChange={e => set('require_positive_pat', e.target.checked)}
            className="rounded border-gray-600 bg-gray-800 text-blue-500" />
          <span className="text-xs text-gray-300">Require Positive PAT (Net Profit &gt; 0)</span>
        </label>
      </div>

      {/* Ranking */}
      <div className={sectionCls}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-gray-200">Ranking Criteria</h3>
          <button type="button" onClick={addRankingCriteria}
            className="text-xs text-blue-400 hover:text-blue-300">+ Add</button>
        </div>
        {form.ranking_criteria.map((c, i) => (
          <div key={i} className="flex gap-2 items-center mb-2">
            <select className={`${inputCls} flex-1`} value={c.metric}
              onChange={e => updateRanking(i, 'metric', e.target.value)}>
              {(metrics.length ? metrics : [
                { metric: 'roce' }, { metric: 'roe' }, { metric: 'pe_ratio' },
                { metric: 'pb_ratio' }, { metric: 'market_cap' }, { metric: 'pat' }
              ]).map(m => <option key={m.metric} value={m.metric}>{m.label || m.metric}</option>)}
            </select>
            <select className="bg-gray-800 border border-gray-700 rounded-md px-2 py-2 text-xs text-white"
              value={c.ascending ? 'asc' : 'desc'}
              onChange={e => updateRanking(i, 'ascending', e.target.value === 'asc')}>
              <option value="desc">↓ Desc</option>
              <option value="asc">↑ Asc</option>
            </select>
            {form.ranking_criteria.length > 1 && (
              <button type="button" onClick={() => removeRankingCriteria(i)}
                className="text-red-400 hover:text-red-300 text-lg leading-none">×</button>
            )}
          </div>
        ))}
        <p className="text-xs text-gray-500 mt-1">
          Multiple criteria → composite rank (average of individual ranks).
        </p>
      </div>

      {/* Position Sizing */}
      <div className={sectionCls}>
        <h3 className="text-sm font-semibold text-gray-200 mb-3">Position Sizing</h3>
        <select className={inputCls} value={form.sizing_method}
          onChange={e => set('sizing_method', e.target.value)}>
          {SIZING_METHODS.map(m => <option key={m} value={m}>{m.replace('_', ' ')}</option>)}
        </select>
        {form.sizing_method === 'metric' && (
          <div className="mt-3">
            <label className={labelCls}>Weight by Metric</label>
            <select className={inputCls} value={form.sizing_metric}
              onChange={e => set('sizing_metric', e.target.value)}>
              {(metrics.length ? metrics : [
                { metric: 'roce' }, { metric: 'roe' }, { metric: 'pat' }
              ]).map(m => <option key={m.metric} value={m.metric}>{m.label || m.metric}</option>)}
            </select>
          </div>
        )}
      </div>

      <button type="submit"
        className="w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold py-3 rounded-lg transition-colors">
        ▶ Run Backtest
      </button>
    </form>
  )
}
