import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'

const fmtDate = (d) => d ? d.slice(0, 7) : ''
const fmtPct = (v) => `${v.toFixed(1)}%`

export default function DrawdownChart({ drawdownSeries }) {
  if (!drawdownSeries || drawdownSeries.length === 0) return null

  const data = drawdownSeries.map(p => ({
    date: fmtDate(p.date),
    Drawdown: p.drawdown,
  }))

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-4">Drawdown Chart</h3>
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
          <defs>
            <linearGradient id="dd" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#ef4444" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 11 }} tickLine={false}
            interval="preserveStartEnd" />
          <YAxis tickFormatter={fmtPct} tick={{ fill: '#6b7280', fontSize: 11 }} tickLine={false}
            axisLine={false} />
          <Tooltip
            formatter={(v) => [`${v.toFixed(2)}%`, 'Drawdown']}
            contentStyle={{ backgroundColor: '#111827', border: '1px solid #374151', borderRadius: 8 }}
            labelStyle={{ color: '#9ca3af' }}
          />
          <Area type="monotone" dataKey="Drawdown" stroke="#ef4444" fill="url(#dd)"
            strokeWidth={2} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
