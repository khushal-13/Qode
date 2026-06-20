import { useState } from 'react'
import * as XLSX from 'xlsx'

export default function PortfolioLog({ logs }) {
  const [expanded, setExpanded] = useState(null)

  if (!logs || logs.length === 0) return null

  const exportCSV = () => {
    const rows = []
    logs.forEach(log => {
      Object.entries(log.holdings || {}).forEach(([symbol, h]) => {
        rows.push({
          Date: log.date,
          Symbol: symbol.replace('.NS', ''),
          Weight: (h.weight * 100).toFixed(2) + '%',
          'Period Return': h.return + '%',
          Sector: h.sector,
          'Portfolio Value': log.portfolio_value,
          'Portfolio Return': log.period_return + '%',
        })
      })
    })

    const ws = XLSX.utils.json_to_sheet(rows)
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, 'Portfolio Log')
    XLSX.writeFile(wb, 'portfolio_log.xlsx')
  }

  const exportCSVRaw = () => {
    const rows = []
    logs.forEach(log => {
      Object.entries(log.holdings || {}).forEach(([symbol, h]) => {
        rows.push([log.date, symbol, h.weight, h.return, h.sector, log.portfolio_value])
      })
    })
    const header = 'Date,Symbol,Weight,Return,Sector,Portfolio Value\n'
    const content = rows.map(r => r.join(',')).join('\n')
    const blob = new Blob([header + content], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'portfolio_log.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-gray-300">Portfolio Logs</h3>
        <div className="flex gap-2">
          <button onClick={exportCSVRaw}
            className="text-xs bg-gray-800 hover:bg-gray-700 text-gray-300 px-3 py-1.5 rounded-md transition-colors">
            Export CSV
          </button>
          <button onClick={exportCSV}
            className="text-xs bg-gray-800 hover:bg-gray-700 text-gray-300 px-3 py-1.5 rounded-md transition-colors">
            Export Excel
          </button>
        </div>
      </div>

      <div className="overflow-x-auto max-h-80 overflow-y-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-gray-500 border-b border-gray-800">
              <th className="text-left pb-2 pr-4">Rebalance Date</th>
              <th className="text-left pb-2 pr-4">Stocks</th>
              <th className="text-right pb-2 pr-4">Period Return</th>
              <th className="text-right pb-2">Portfolio Value</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log, i) => (
              <>
                <tr key={i}
                  className="border-b border-gray-800/50 cursor-pointer hover:bg-gray-800/30 transition-colors"
                  onClick={() => setExpanded(expanded === i ? null : i)}>
                  <td className="py-2 pr-4 text-gray-300 font-mono">{log.date}</td>
                  <td className="py-2 pr-4 text-gray-400">
                    {Object.keys(log.holdings || {}).length} stocks
                    <span className="ml-1 text-gray-600">{expanded === i ? '▲' : '▼'}</span>
                  </td>
                  <td className={`py-2 pr-4 text-right font-semibold
                    ${log.period_return >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {log.period_return > 0 ? '+' : ''}{log.period_return}%
                  </td>
                  <td className="py-2 text-right text-gray-300">
                    ₹{Number(log.portfolio_value).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                  </td>
                </tr>
                {expanded === i && (
                  <tr key={`${i}-detail`}>
                    <td colSpan={4} className="pb-3 pt-1">
                      <div className="bg-gray-800/50 rounded-lg p-3 grid grid-cols-3 gap-1">
                        {Object.entries(log.holdings || {}).map(([sym, h]) => (
                          <div key={sym} className="flex items-center justify-between px-2 py-1">
                            <span className="text-gray-300 font-mono text-xs">{sym.replace('.NS', '')}</span>
                            <span className="text-gray-500 text-xs">{(h.weight * 100).toFixed(1)}%</span>
                            <span className={`text-xs font-medium ${h.return >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                              {h.return > 0 ? '+' : ''}{h.return}%
                            </span>
                          </div>
                        ))}
                      </div>
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
