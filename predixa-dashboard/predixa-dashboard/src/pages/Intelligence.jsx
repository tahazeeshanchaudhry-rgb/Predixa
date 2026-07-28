import { useNavigate } from 'react-router-dom'
import { UploadCloud } from 'lucide-react'
import {
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine,
  BarChart, Bar, Cell,
} from 'recharts'
import MetricCard from '../components/MetricCard.jsx'
import { RiskBadge } from '../components/Badge.jsx'
import { useJob } from '../App.jsx'

const DECISION_CONFIG = {
  'RESTOCK MORE':    { color: '#10B981', bg: '#022C22', icon: '📦' },
  'MAINTAIN':        { color: '#F59E0B', bg: '#1C1000', icon: '✅' },
  'OPTIMIZE':        { color: '#3B82F6', bg: '#0C1A2E', icon: '⚙️' },
  'STOP / DISCOUNT': { color: '#EF4444', bg: '#200000', icon: '📉' },
}

const ScatterTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null
  const d = payload[0]?.payload
  return (
    <div style={{
      background: '#0D1117', border: '1px solid #1E2530',
      borderRadius: 8, padding: '10px 14px', fontSize: 12,
    }}>
      <div style={{ fontWeight: 600, color: '#E2E8F0', marginBottom: 5 }}>{d?.name}</div>
      <div style={{ color: '#64748B' }}>Growth: <span style={{ color: '#E2E8F0', fontFamily: 'DM Mono,monospace' }}>{d?.x}%</span></div>
      <div style={{ color: '#64748B' }}>Profit: <span style={{ color: '#E2E8F0', fontFamily: 'DM Mono,monospace' }}>{Number(d?.y).toLocaleString()}</span></div>
      <div style={{ color: '#64748B' }}>MAPE: <span style={{ color: '#E2E8F0', fontFamily: 'DM Mono,monospace' }}>{d?.mape}%</span></div>
    </div>
  )
}

export default function Intelligence() {
  const { jobResult } = useJob()
  const navigate      = useNavigate()

  if (!jobResult?.report?.length) return (
    <div className="fade-up empty-state">
      <div className="empty-state-icon">🧠</div>
      <div style={{ fontSize: 18, fontWeight: 600, color: '#E2E8F0', marginBottom: 8 }}>
        No Data Yet
      </div>
      <div className="empty-state-text">Run an analysis to see business intelligence</div>
      <button className="btn btn-primary" style={{ marginTop: 20 }}
        onClick={() => navigate('/upload')}>
        <UploadCloud size={15} /> New Analysis
      </button>
    </div>
  )

  const report = jobResult.report

  // Decision matrix
  const decisions = {}
  report.forEach(r => {
    const d = r.Decision || 'OTHER'
    if (!decisions[d]) decisions[d] = []
    decisions[d].push(r.Product)
  })

  // Scatter data
  const scatterData = report.map(r => ({
    name:   r.Product,
    x:      r['Growth_%']   ?? 0,
    y:      r.Profit        ?? 0,
    mape:   r['MAPE_%']     ?? 0,
    risk:   r.Risk_Level    ?? '',
  }))

  // Margin bar chart
  const marginData = report
    .map(r => ({ name: r.Product.replace('Product_','P'), margin: r['Profit_Margin_%'] ?? 0 }))
    .sort((a,b) => b.margin - a.margin)

  // Risk sorted
  const riskSorted = [...report].sort((a,b) => {
    const order = { 'HIGH RISK':0, 'MEDIUM RISK':1, 'LOW RISK':2 }
    return (order[a.Risk_Level]??3) - (order[b.Risk_Level]??3)
  })

  const avgMargin  = (report.reduce((a,r) => a+(r['Profit_Margin_%']??0),0)/report.length).toFixed(1)
  const highRisk   = report.filter(r=>r.Risk_Level==='HIGH RISK').length
  const restockCnt = (decisions['RESTOCK MORE']||[]).length
  const stopCnt    = (decisions['STOP / DISCOUNT']||[]).length

  const MarginTooltip = ({ active, payload }) => {
    if (!active || !payload?.length) return null
    return (
      <div style={{ background:'#0D1117', border:'1px solid #1E2530', borderRadius:8, padding:'8px 12px', fontSize:12 }}>
        <div style={{ color:'#94A3B8' }}>{payload[0]?.payload?.name}</div>
        <div style={{ color:'#F59E0B', fontFamily:'DM Mono,monospace', marginTop:3 }}>
          Margin: {payload[0]?.value}%
        </div>
      </div>
    )
  }

  return (
    <div className="fade-up">
      <div className="page-title">Business Intelligence</div>
      <div className="page-sub">Strategic overview across all {report.length} products</div>
      <hr className="gold-rule" />

      {/* KPI strip */}
      <div className="grid-4 mb-24">
        <MetricCard label="Avg Profit Margin" value={avgMargin} suffix="%" icon="💰"
          color={+avgMargin > 20 ? '#10B981' : +avgMargin > 10 ? '#F59E0B' : '#EF4444'} />
        <MetricCard label="Restock Now"     value={restockCnt} icon="📦" color="#10B981" />
        <MetricCard label="High Risk"       value={highRisk}   icon="⚠️" color={highRisk>0?'#EF4444':'#10B981'} />
        <MetricCard label="Stop / Discount" value={stopCnt}    icon="📉" color={stopCnt>0?'#EF4444':'#64748B'} />
      </div>

      {/* Decision matrix */}
      <div className="section-label mb-12">Decision Matrix</div>
      <div className="grid-4 mb-24">
        {Object.entries(DECISION_CONFIG).map(([dec, cfg]) => {
          const prods = decisions[dec] || []
          return (
            <div key={dec} className="card" style={{ borderColor: cfg.color+'22', textAlign:'center' }}>
              <div style={{ fontSize:28, marginBottom:8 }}>{cfg.icon}</div>
              <div style={{
                fontFamily:'DM Mono,monospace', fontSize:28, fontWeight:600,
                color:cfg.color,
              }}>{prods.length}</div>
              <div style={{
                fontSize:11, fontWeight:700, color:cfg.color,
                letterSpacing:'.05em', margin:'4px 0 12px',
              }}>{dec}</div>
              <div style={{ fontSize:11, color:'#475569', lineHeight:1.7 }}>
                {prods.length > 0 ? prods.join(', ') : '—'}
              </div>
            </div>
          )
        })}
      </div>

      {/* Risk heatmap */}
      <div className="section-label mb-12">Risk Heatmap</div>
      <div className="card mb-24" style={{ padding: '8px 0' }}>
        {riskSorted.map((row, i) => {
          const rc = row.Risk_Level === 'HIGH RISK'   ? '#EF4444'
                   : row.Risk_Level === 'MEDIUM RISK' ? '#F59E0B' : '#10B981'
          const growth  = row['Growth_%'] ?? 0
          const barPct  = Math.min(Math.abs(growth), 100)
          const barColor= growth >= 0 ? '#10B981' : '#EF4444'
          return (
            <div key={i} style={{
              display:'flex', alignItems:'center', gap:14,
              padding:'10px 18px',
              borderBottom: i < riskSorted.length-1 ? '1px solid #161D27' : 'none',
              flexWrap:'wrap',
            }}>
              <div style={{ width:130, fontSize:13, fontWeight:600, color:'#E2E8F0' }}>
                {row.Product}
              </div>
              <div style={{ flex:1, minWidth:100 }}>
                <div style={{ background:'#1E2530', borderRadius:3, height:4, overflow:'hidden' }}>
                  <div style={{
                    width:`${barPct}%`, height:4, borderRadius:3,
                    background:barColor, transition:'width .4s ease',
                  }} />
                </div>
                <div style={{ fontSize:10, color:barColor, marginTop:3 }}>
                  Growth: {growth > 0 ? '+' : ''}{growth}%
                </div>
              </div>
              <RiskBadge risk={row.Risk_Level || 'LOW RISK'} />
              <div style={{ fontSize:12, color:'#64748B', minWidth:110, textAlign:'right' }}>
                Confidence:{' '}
                <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace', fontWeight:500 }}>
                  {row.Confidence_Score ?? '—'}
                </span>
              </div>
              <div style={{ fontSize:12, color:'#64748B', minWidth:80, textAlign:'right' }}>
                MAPE:{' '}
                <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace', fontWeight:500 }}>
                  {row['MAPE_%'] ?? '—'}%
                </span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Charts row */}
      <div className="intel-chart-row" style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:20, marginBottom:24 }}>

        {/* Profit vs Growth scatter */}
        <div className="card">
          <div style={{ fontSize:14, fontWeight:600, color:'#E2E8F0', marginBottom:14 }}>
            Profit vs Growth
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <ScatterChart margin={{ top:4, right:8, bottom:0, left:-16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E2530" />
              <XAxis dataKey="x" name="Growth" tick={{ fill:'#475569', fontSize:11 }}
                axisLine={false} tickLine={false} label={{ value:'Growth %', position:'insideBottom', offset:-2, fill:'#475569', fontSize:11 }} />
              <YAxis dataKey="y" name="Profit" tick={{ fill:'#475569', fontSize:11 }}
                axisLine={false} tickLine={false} />
              <Tooltip content={<ScatterTooltip />} cursor={{ strokeDasharray:'3 3', stroke:'#F59E0B33' }} />
              <ReferenceLine x={0} stroke="#1E2530" />
              <ReferenceLine y={0} stroke="#1E2530" />
              <Scatter data={scatterData} shape={(props) => {
                const { cx, cy, payload } = props
                const color = (payload.y ?? 0) >= 0 ? '#10B981' : '#EF4444'
                return (
                  <g>
                    <circle cx={cx} cy={cy} r={6} fill={color} fillOpacity={0.8}
                      stroke="#07090F" strokeWidth={2} />
                  </g>
                )
              }} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>

        {/* Profit margin bar chart */}
        <div className="card">
          <div style={{ fontSize:14, fontWeight:600, color:'#E2E8F0', marginBottom:14 }}>
            Profit Margin by Product
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={marginData} margin={{ top:4, right:8, bottom:0, left:-16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E2530" vertical={false} />
              <XAxis dataKey="name" tick={{ fill:'#475569', fontSize:11 }}
                axisLine={false} tickLine={false} />
              <YAxis tick={{ fill:'#475569', fontSize:11 }} axisLine={false} tickLine={false} />
              <Tooltip content={<MarginTooltip />} cursor={{ fill:'rgba(245,158,11,.05)' }} />
              <ReferenceLine y={20} stroke="#10B981" strokeDasharray="4 3" strokeOpacity={.5} />
              <ReferenceLine y={10} stroke="#F59E0B" strokeDasharray="4 3" strokeOpacity={.5} />
              <Bar dataKey="margin" radius={[4,4,0,0]}>
                {marginData.map((d,i) => (
                  <Cell key={i}
                    fill={d.margin>=20 ? '#10B981' : d.margin>=10 ? '#F59E0B' : '#EF4444'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div style={{ display:'flex', gap:16, marginTop:10, fontSize:11, color:'#475569' }}>
            <span><span style={{color:'#10B981'}}>●</span> ≥20% Good</span>
            <span><span style={{color:'#F59E0B'}}>●</span> ≥10% OK</span>
            <span><span style={{color:'#EF4444'}}>●</span> &lt;10% Poor</span>
          </div>
        </div>
      </div>

      {/* Reorder priority queue */}
      <div className="section-label mb-12">Reorder Priority Queue</div>
      <div className="card" style={{ padding:'8px 0' }}>
        {report.filter(r => r.Reorder).length > 0 ? (
          report
            .filter(r => r.Reorder)
            .sort((a,b) => (b.Reorder?.Recommended_Order??0) - (a.Reorder?.Recommended_Order??0))
            .map((row, i, arr) => {
              const qty   = row.Reorder?.Recommended_Order ?? 0
              const color = qty > 50 ? '#EF4444' : qty > 20 ? '#F59E0B' : '#10B981'
              return (
                <div key={i} style={{
                  display:'flex', alignItems:'center', gap:16,
                  padding:'12px 18px', flexWrap:'wrap',
                  borderBottom: i < arr.length-1 ? '1px solid #161D27' : 'none',
                }}>
                  <div style={{ width:140, fontSize:13, fontWeight:600, color:'#E2E8F0' }}>
                    {row.Product}
                  </div>
                  <div style={{ fontSize:12, color:'#64748B' }}>
                    Daily demand:{' '}
                    <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace' }}>
                      {row.Reorder.Daily_Demand}
                    </span>
                  </div>
                  <div style={{ fontSize:12, color:'#64748B' }}>
                    Safety stock:{' '}
                    <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace' }}>
                      {row.Reorder.Safety_Stock}
                    </span>
                  </div>
                  <div style={{ fontSize:12, color:'#64748B' }}>
                    Reorder point:{' '}
                    <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace' }}>
                      {row.Reorder.Reorder_Point}
                    </span>
                  </div>
                  <div style={{ marginLeft:'auto' }}>
                    <span style={{
                      fontFamily:'DM Mono,monospace', fontSize:16, fontWeight:700,
                      color:color, background:color+'11',
                      padding:'5px 16px', borderRadius:8,
                      border:`1px solid ${color}33`,
                    }}>
                      Order {qty} units
                    </span>
                  </div>
                </div>
              )
            })
        ) : (
          <div style={{ textAlign:'center', padding:'24px', color:'#334155', fontSize:13 }}>
            No reorder data available — run analysis with inventory data
          </div>
        )}
      </div>
    </div>
  )
}
