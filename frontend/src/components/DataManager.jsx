import { useState, useEffect } from 'react'
import { triggerDataFetch, getDataFetchStatus } from '../api/client'

export default function DataManager() {
  const [status, setStatus] = useState(null)
  const [startDate, setStartDate] = useState('2015-01-01')
  const [fetching, setFetching] = useState(false)
  const [msg, setMsg] = useState(null)

  const poll = () => {
    getDataFetchStatus().then(r => setStatus(r.data)).catch(() => {})
  }

  useEffect(() => {
    poll()
    const interval = setInterval(poll, 5000)
    return () => clearInterval(interval)
  }, [])

  const handleFetch = async () => {
    setFetching(true)
    setMsg(null)
    try {
      const res = await triggerDataFetch(startDate)
      setMsg({ type: 'success', text: res.data.message })
    } catch (err) {
      setMsg({ type: 'error', text: err?.response?.data?.detail || err.message })
    } finally {
      setFetching(false)
    }
  }

  return (
    <div className="max-w-2xl space-y-6">
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-6">
        <h3 className="text-base font-semibold text-white mb-1">Data Ingestion</h3>
        <p className="text-sm text-gray-400 mb-5">
          Fetches OHLCV price data + annual fundamentals for 120+ NSE-listed Indian stocks
          via Yahoo Finance and stores them in PostgreSQL. This runs as a background task
          and may take 5–15 minutes.
        </p>

        <div className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-xs text-gray-400 mb-1">Historical Data Start</label>
            <input type="date" value={startDate} onChange={e => setStartDate(e.target.value)}
              className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-sm text-white" />
          </div>
          <button onClick={handleFetch} disabled={fetching || status?.running}
            className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold px-5 py-2 rounded-lg transition-colors">
            {status?.running ? '⏳ Running…' : '⬇ Fetch Data'}
          </button>
        </div>

        {msg && (
          <div className={`mt-4 rounded-lg p-3 text-sm ${
            msg.type === 'success'
              ? 'bg-green-900/30 border border-green-700 text-green-300'
              : 'bg-red-900/30 border border-red-700 text-red-300'
          }`}>
            {msg.text}
          </div>
        )}
      </div>

      {status && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-3">Fetch Status</h3>
          <div className="flex items-center gap-3 mb-3">
            <div className={`w-2.5 h-2.5 rounded-full ${status.running ? 'bg-yellow-400 animate-pulse' : 'bg-green-400'}`} />
            <span className="text-sm text-gray-300">{status.running ? 'Running' : 'Idle'}</span>
          </div>
          {status.last_result && (
            <div className="grid grid-cols-3 gap-3">
              {[
                { label: 'Companies', value: status.last_result.companies },
                { label: 'Price Rows', value: status.last_result.price_rows?.toLocaleString() },
                { label: 'Errors', value: status.last_result.errors?.length ?? 0 },
              ].map(item => (
                <div key={item.label} className="bg-gray-800 rounded-lg p-3 text-center">
                  <p className="text-xs text-gray-500">{item.label}</p>
                  <p className="text-lg font-bold text-white">{item.value}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-gray-300 mb-2">Data Sources</h3>
        <ul className="text-sm text-gray-400 space-y-1">
          <li>• <strong className="text-gray-200">Yahoo Finance (yfinance)</strong> — OHLCV prices, annual P&amp;L, Balance Sheet, Cash Flow</li>
          <li>• <strong className="text-gray-200">120+ NSE stocks</strong> — Nifty 100 + selected mid-caps</li>
          <li>• <strong className="text-gray-200">Ratios computed</strong> — ROCE, ROE, Market Cap, P/E, P/B, EV/EBITDA</li>
          <li>• <strong className="text-gray-200">Benchmark</strong> — Nifty 50 index (^NSEI) for comparison</li>
        </ul>
      </div>
    </div>
  )
}
