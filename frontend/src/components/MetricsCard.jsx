export default function MetricsCard({ metrics }) {
  if (!metrics) return null

  const isNumber = (v) => typeof v === 'number' && Number.isFinite(v)
  const formatPct = (v) => isNumber(v) ? `${v > 0 ? '+' : ''}${v.toFixed(2)}%` : '-'
  const formatNum = (v) => isNumber(v) ? v.toFixed(3) : '-'
  const formatINR = (v) => isNumber(v)
    ? `Rs ${Number(v).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
    : '-'

  const cards = [
    { label: 'CAGR', value: formatPct(metrics.cagr), color: metrics.cagr > 0 ? 'text-green-400' : 'text-red-400' },
    { label: 'Total Return', value: formatPct(metrics.total_return), color: metrics.total_return > 0 ? 'text-green-400' : 'text-red-400' },
    { label: 'Max Drawdown', value: formatPct(isNumber(metrics.max_drawdown) ? -Math.abs(metrics.max_drawdown) : null), color: 'text-red-400' },
    { label: 'Sharpe Ratio', value: formatNum(metrics.sharpe_ratio), color: metrics.sharpe_ratio > 1 ? 'text-green-400' : metrics.sharpe_ratio > 0 ? 'text-yellow-400' : 'text-red-400' },
    { label: 'Sortino Ratio', value: formatNum(metrics.sortino_ratio), color: metrics.sortino_ratio > 1 ? 'text-green-400' : 'text-yellow-400' },
    { label: 'Calmar Ratio', value: formatNum(metrics.calmar_ratio), color: 'text-blue-400' },
    { label: 'Volatility (Ann.)', value: formatPct(metrics.annualised_volatility), color: 'text-yellow-400' },
    { label: 'Final Value', value: formatINR(metrics.final_value), color: 'text-white' },
  ]

  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-300 mb-3">Performance Metrics</h3>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {cards.map(card => (
          <div key={card.label} className="bg-gray-900 border border-gray-800 rounded-lg p-3">
            <p className="text-xs text-gray-500 mb-1">{card.label}</p>
            <p className={`text-lg font-bold ${card.color}`}>{card.value}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
