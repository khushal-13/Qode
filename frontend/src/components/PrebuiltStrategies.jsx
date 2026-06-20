import { useState, useEffect } from 'react'
import { getPrebuiltStrategies, runPrebuiltStrategy } from '../api/client'
import ResultsDashboard from './ResultsDashboard'

export default function PrebuiltStrategies() {
  const [strategies, setStrategies] = useState([])
  const [selected, setSelected] = useState(null)
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [startDate, setStartDate] = useState('2018-01-01')
  const [endDate, setEndDate] = useState('2023-12-31')
  const [capital, setCapital] = useState(1000000)

  useEffect(() => {
    getPrebuiltStrategies().then(r => setStrategies(r.data)).catch(() => {})
  }, [])

  const run = async (strategy) => {
    setSelected(strategy.id)
    setLoading(true)
    setError(null)
    setResults(null)
    try {
      const res = await runPrebuiltStrategy(strategy.id, {
        start_date: startDate,
        end_date: endDate,
        initial_capital: capital,
      })
      setResults(res.data)
    } catch (err) {
      setError(err?.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
        <h3 className="text-sm font-semibold text-gray-200 mb-4">Backtest Parameters</h3>
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-gray-400 mb-1">Start Date</label>
            <input type="date" value={startDate} onChange={e => setStartDate(e.target.value)}
              className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-sm text-white" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">End Date</label>
            <input type="date" value={endDate} onChange={e => setEndDate(e.target.value)}
              className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-sm text-white" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Initial Capital (₹)</label>
            <input type="number" value={capital} onChange={e => setCapital(Number(e.target.value))}
              className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-sm text-white" />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {strategies.map(s => (
          <div key={s.id}
            className={`bg-gray-900 border rounded-xl p-5 cursor-pointer transition-all
              ${selected === s.id ? 'border-blue-500' : 'border-gray-800 hover:border-gray-700'}`}>
            <h4 className="font-semibold text-white mb-2">{s.name}</h4>
            <p className="text-xs text-gray-400 mb-4">{s.description}</p>
            <div className="flex flex-wrap gap-1 mb-4">
              {Object.entries(s.config).filter(([k]) => !['ranking_criteria'].includes(k)).map(([k, v]) => (
                <span key={k} className="text-xs bg-gray-800 text-gray-300 px-2 py-0.5 rounded-full">
                  {k.replace(/_/g, ' ')}: {String(v)}
                </span>
              ))}
            </div>
            <button onClick={() => run(s)} disabled={loading && selected === s.id}
              className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-sm font-medium py-2 rounded-lg transition-colors">
              {loading && selected === s.id ? 'Running…' : '▶ Run Strategy'}
            </button>
          </div>
        ))}
      </div>

      {error && (
        <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300">
          {error}
        </div>
      )}
      {loading && (
        <div className="flex items-center justify-center h-40 text-gray-400">
          <div className="text-center">
            <div className="w-10 h-10 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p>Running strategy...</p>
          </div>
        </div>
      )}
      {results && !loading && <ResultsDashboard results={results} />}
    </div>
  )
}
