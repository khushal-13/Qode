export default function WinnersLosers({ winners, losers }) {
  if (!winners && !losers) return null

  const Row = ({ item, isWinner }) => (
    <div className="flex items-center justify-between py-1.5 border-b border-gray-800 last:border-0">
      <span className="text-sm text-gray-200 font-mono">{item.symbol.replace('.NS', '')}</span>
      <span className={`text-sm font-semibold ${isWinner ? 'text-green-400' : 'text-red-400'}`}>
        {item.total_return > 0 ? '+' : ''}{item.total_return.toFixed(1)}%
      </span>
    </div>
  )

  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
        <h3 className="text-sm font-semibold text-green-400 mb-3">🏆 Top Winners</h3>
        {(winners || []).map(w => <Row key={w.symbol} item={w} isWinner />)}
      </div>
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
        <h3 className="text-sm font-semibold text-red-400 mb-3">📉 Top Losers</h3>
        {(losers || []).map(l => <Row key={l.symbol} item={l} isWinner={false} />)}
      </div>
    </div>
  )
}
