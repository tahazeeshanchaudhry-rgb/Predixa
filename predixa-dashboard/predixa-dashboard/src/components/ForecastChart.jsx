import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine, Legend,
} from 'recharts'

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div style={{
      background: '#0D1117', border: '1px solid #F59E0B44',
      borderRadius: 8, padding: '10px 14px',
      fontFamily: 'DM Sans,sans-serif',
    }}>
      <div style={{ fontSize: 11, color: '#64748B', marginBottom: 6 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 3 }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', background: p.color }} />
          <span style={{ fontSize: 12, color: '#94A3B8' }}>{p.name}:</span>
          <span style={{ fontSize: 13, fontWeight: 600, color: '#E2E8F0',
                         fontFamily: 'DM Mono,monospace' }}>
            {typeof p.value === 'number' ? p.value.toFixed(1) : p.value}
          </span>
        </div>
      ))}
    </div>
  )
}

export default function ForecastChart({ predictions = [], backtest = null }) {
  const data = predictions.map((v, i) => ({
    name: `Day ${i + 1}`,
    Forecast: typeof v === 'number' ? +v.toFixed(1) : v,
  }))

  if (backtest?.Actual && backtest?.Predicted) {
    backtest.Actual.forEach((a, i) => {
      if (data[i]) {
        data[i].Actual    = +a.toFixed(1)
        data[i].Predicted = +backtest.Predicted[i].toFixed(1)
      }
    })
  }

  const hasBacktest = data.some(d => d.Actual !== undefined)

  return (
    <ResponsiveContainer width="100%" height={220}>
      <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -10 }}>
        <defs>
          <linearGradient id="goldGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#F59E0B" stopOpacity={0.25} />
            <stop offset="100%" stopColor="#F59E0B" stopOpacity={0.0}  />
          </linearGradient>
          <linearGradient id="blueGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#3B82F6" stopOpacity={0.2} />
            <stop offset="100%" stopColor="#3B82F6" stopOpacity={0.0} />
          </linearGradient>
          <linearGradient id="greenGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#10B981" stopOpacity={0.2} />
            <stop offset="100%" stopColor="#10B981" stopOpacity={0.0} />
          </linearGradient>
        </defs>

        <CartesianGrid strokeDasharray="3 3" stroke="#1E2530" vertical={false} />
        <XAxis dataKey="name" tick={{ fill: '#475569', fontSize: 11 }}
               axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: '#475569', fontSize: 11 }}
               axisLine={false} tickLine={false} width={40} />
        <Tooltip content={<CustomTooltip />} cursor={{ stroke: '#F59E0B33', strokeWidth: 1 }} />

        {hasBacktest && (
          <Legend
            wrapperStyle={{ fontSize: 11, color: '#64748B', paddingTop: 8 }}
            iconSize={8}
            iconType="circle"
          />
        )}

        <Area
          type="monotone"
          dataKey="Forecast"
          stroke="#F59E0B"
          strokeWidth={2.5}
          fill="url(#goldGrad)"
          dot={{ fill: '#F59E0B', r: 4, strokeWidth: 0 }}
          activeDot={{ r: 6, fill: '#F59E0B', stroke: '#07090F', strokeWidth: 2 }}
        />

        {hasBacktest && (
          <>
            <Area type="monotone" dataKey="Actual"
              stroke="#10B981" strokeWidth={2}
              fill="url(#greenGrad)"
              dot={{ fill: '#10B981', r: 3, strokeWidth: 0 }}
              activeDot={{ r: 5, fill: '#10B981', stroke: '#07090F', strokeWidth: 2 }}
            />
            <Area type="monotone" dataKey="Predicted"
              stroke="#3B82F6" strokeWidth={2} strokeDasharray="5 3"
              fill="url(#blueGrad)"
              dot={{ fill: '#3B82F6', r: 3, strokeWidth: 0 }}
              activeDot={{ r: 5, fill: '#3B82F6', stroke: '#07090F', strokeWidth: 2 }}
            />
          </>
        )}
      </AreaChart>
    </ResponsiveContainer>
  )
}
