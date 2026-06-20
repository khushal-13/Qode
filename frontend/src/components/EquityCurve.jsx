import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts'

const fmt = (v) => `₹${(v / 1_000_000).toFixed(2)}M`
const fmtDate = (d) => d ? d.slice(0, 7) : ''

export default function EquityCurve({ equityCurve, benchmarkCurve }) {
  if (!equityCurve || equityCurve.length === 0) return null

  // Merge benchmark if available
  const benchMap = {}
  if (benchmarkCurve) {
    benchmarkCurve.forEach(b => { benchMap[b.date] = b.value })
  }

  const data = equityCurve.map(p => ({
    date: fmtDate(p.date),
    Portfolio: p.value,
    ...(benchMap[p.date] ? { Benchmark: benchMap[p.date] } : {}),
  }))

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-4">Equity Curve</h3>
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
          <defs>
            <linearGradient id="portfolio" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="benchmark" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.2} />
              <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 11 }} tickLine={false}
            interval="preserveStartEnd" />
          <YAxis tickFormatter={fmt} tick={{ fill: '#6b7280', fontSize: 11 }} tickLine={false}
            axisLine={false} />
          <Tooltip
            formatter={(v, name) => [fmt(v), name]}
            contentStyle={{ backgroundColor: '#111827', border: '1px solid #374151', borderRadius: 8 }}
            labelStyle={{ color: '#9ca3af' }}
          />
          <Legend wrapperStyle={{ color: '#9ca3af', fontSize: 12 }} />
          <Area type="monotone" dataKey="Portfolio" stroke="#3b82f6" fill="url(#portfolio)"
            strokeWidth={2} dot={false} />
          {benchmarkCurve && (
            <Area type="monotone" dataKey="Benchmark" stroke="#f59e0b" fill="url(#benchmark)"
              strokeWidth={2} dot={false} />
          )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
