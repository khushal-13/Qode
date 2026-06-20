import { useState } from 'react'
import BacktestForm from './components/BacktestForm'
import ResultsDashboard from './components/ResultsDashboard'
import PrebuiltStrategies from './components/PrebuiltStrategies'
import DataManager from './components/DataManager'

const TABS = ['Backtest', 'Prebuilt Strategies', 'Data Manager']

export default function App() {
  const [activeTab, setActiveTab] = useState('Backtest')
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  return (
    <div className="min-h-screen bg-gray-950">
      {/* Header */}
      <header className="bg-gray-900 border-b border-gray-800 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-white">
              📈 Equity Backtesting Platform
            </h1>
            <p className="text-xs text-gray-400 mt-0.5">
              Indian NSE Stocks · Fundamental Strategy Testing
            </p>
          </div>
          <nav className="flex gap-1">
            {TABS.map((tab) => (
              <button
                key={tab}
                onClick={() => { setActiveTab(tab); setResults(null); setError(null); setLoading(false) }}
                className={`px-4 py-2 rounded-md text-sm font-medium transition-colors
                  ${activeTab === tab
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-400 hover:text-white hover:bg-gray-800'}`}
              >
                {tab}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {/* Main */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {activeTab === 'Backtest' && (
          <div className="grid grid-cols-1 xl:grid-cols-[380px_1fr] gap-6">
            <BacktestForm
              onResults={(r) => { setResults(r); setError(null) }}
              onLoading={setLoading}
              onError={setError}
            />
            <div>
              {loading && (
                <div className="flex items-center justify-center h-64 text-gray-400">
                  <div className="text-center">
                    <div className="w-10 h-10 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
                    <p>Running backtest…</p>
                  </div>
                </div>
              )}
              {error && (
                <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300">
                  <strong>Error:</strong> {error}
                </div>
              )}
              {results && !loading && <ResultsDashboard results={results} />}
              {!results && !loading && !error && (
                <div className="flex items-center justify-center h-64 text-gray-600 border-2 border-dashed border-gray-800 rounded-xl">
                  <p>Configure and run a backtest to see results here.</p>
                </div>
              )}
            </div>
          </div>
        )}
        {activeTab === 'Prebuilt Strategies' && (
          <PrebuiltStrategies onResults={setResults} />
        )}
        {activeTab === 'Data Manager' && <DataManager />}
      </main>
    </div>
  )
}
