import MetricsCard from './MetricsCard'
import EquityCurve from './EquityCurve'
import DrawdownChart from './DrawdownChart'
import WinnersLosers from './WinnersLosers'
import PortfolioLog from './PortfolioLog'

export default function ResultsDashboard({ results }) {
  if (!results) return null

  const { equity_curve, drawdown_series, portfolio_logs, metrics, winners, losers, warnings } = results
  const hasTrades = portfolio_logs && portfolio_logs.length > 0
  const resultWarnings = warnings || []

  return (
    <div className="space-y-5">
      {resultWarnings.length > 0 && (
        <div className="bg-yellow-950/40 border border-yellow-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-yellow-300 mb-2">Backtest Warning</h3>
          <div className="space-y-1">
            {resultWarnings.map((warning, i) => (
              <p key={i} className="text-sm text-yellow-100/80">{warning}</p>
            ))}
          </div>
        </div>
      )}
      <MetricsCard metrics={metrics} />
      {!hasTrades && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-1">No Holdings Selected</h3>
          <p className="text-sm text-gray-500">
            The filters did not produce an investable universe on any rebalance date, so the portfolio stayed at the initial capital.
          </p>
        </div>
      )}
      <EquityCurve equityCurve={equity_curve} />
      <DrawdownChart drawdownSeries={drawdown_series} />
      <WinnersLosers winners={winners} losers={losers} />
      <PortfolioLog logs={portfolio_logs} />
    </div>
  )
}
