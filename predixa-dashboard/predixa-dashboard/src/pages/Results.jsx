import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarChart2, TrendingUp, TrendingDown, ChevronDown, ChevronUp, UploadCloud } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts'
import MetricCard from '../components/MetricCard.jsx'
import ForecastChart from '../components/ForecastChart.jsx'
import { GradeBadge, DecisionBadge, RiskBadge } from '../components/Badge.jsx'
import { useJob } from '../App.jsx'

function Rec({ text }) {
  const isGood = /✅|🚀|📦/.test(text)
  const isBad  = /❌|🔻|📉/.test(text)
  const isWarn = /⚠️|🔍/.test(text)
  const [color, bg] = isGood ? ['#10B981','rgba(16,185,129,.08)']
                    : isBad  ? ['#EF4444','rgba(239,68,68,.08)']
                    : isWarn ? ['#F59E0B','rgba(245,158,11,.08)']
                    :          ['#3B82F6','rgba(59,130,246,.08)']
  return (
    <div style={{
      display: 'flex', alignItems: 'flex-start', gap: 10,
      padding: '9px 12px', borderRadius: 8,
      background: bg, borderLeft: `3px solid ${color}`,
      marginBottom: 6, fontSize: 13, color: '#E2E8F0',
    }}>
      {text}
    </div>
  )
}

function AccuracyBar({ report }) {
  const data = report.map(r => ({
    name: r.Product.replace('Product_','P'),
    MAPE: r['MAPE_%'] ?? 0,
  }))
  const CustomTooltip = ({ active, payload }) => {
    if (!active || !payload?.length) return null
    return (
      <div style={{ background:'#0D1117', border:'1px solid #1E2530',
                    borderRadius:8, padding:'8px 12px', fontSize:12 }}>
        <div style={{ color:'#94A3B8' }}>{payload[0]?.payload?.name}</div>
        <div style={{ color:'#F59E0B', fontFamily:'DM Mono,monospace', marginTop:3 }}>
          MAPE: {payload[0]?.value}%
        </div>
      </div>
    )
  }
  return (
    <ResponsiveContainer width="100%" height={180}>
      <BarChart data={data} margin={{ top:4, right:8, bottom:0, left:-16 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1E2530" vertical={false} />
        <XAxis dataKey="name" tick={{ fill:'#475569', fontSize:11 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill:'#475569', fontSize:11 }} axisLine={false} tickLine={false} />
        <Tooltip content={<CustomTooltip />} cursor={{ fill:'rgba(245,158,11,.05)' }} />
        <ReferenceLine y={10} stroke="#10B981" strokeDasharray="4 3" strokeOpacity={.6} />
        <ReferenceLine y={20} stroke="#F59E0B" strokeDasharray="4 3" strokeOpacity={.6} />
        <Bar dataKey="MAPE" radius={[4,4,0,0]}>
          {data.map((d, i) => (
            <Cell key={i}
              fill={d.MAPE < 10 ? '#10B981' : d.MAPE < 20 ? '#F59E0B' : '#EF4444'}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export default function Results() {
  const { jobResult }  = useJob()
  const navigate       = useNavigate()
  const [activeTab, setActiveTab] = useState(0)
  const [expanded, setExpanded]   = useState({})

  if (!jobResult?.report?.length) return (
    <div className="fade-up empty-state">
      <div className="empty-state-icon">📊</div>
      <div style={{ fontSize: 18, fontWeight: 600, color: '#E2E8F0', marginBottom: 8 }}>
        No Results Yet
      </div>
      <div className="empty-state-text">Run an analysis to see forecast results here</div>
      <button className="btn btn-primary" style={{ marginTop: 20 }}
        onClick={() => navigate('/upload')}>
        <UploadCloud size={15} /> New Analysis
      </button>
    </div>
  )

  const report = jobResult.report
  const n      = report.length
  const avgGrowth  = (report.reduce((a,r) => a + (r['Growth_%'] ?? 0), 0) / n).toFixed(1)
  const avgMape    = (report.reduce((a,r) => a + (r['MAPE_%']   ?? 0), 0) / n).toFixed(1)
  const totalProfit= report.reduce((a,r) => a + (r.Profit ?? 0), 0).toFixed(0)
  const highDemand = report.filter(r => r.Demand_Level === 'High').length

  const row = report[activeTab] || {}
  const recs = typeof row.All_Recommendations === 'string'
    ? row.All_Recommendations.split(' | ')
    : (row.All_Recommendations || [])

  return (
    <div className="fade-up">
      <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between' }}>
        <div>
          <div className="page-title">Forecast Results</div>
          <div className="page-sub">
            {n} product{n!==1?'s':''} analysed · Job {jobResult.job_id} · {jobResult.timestamp?.slice(0,10)}
          </div>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={() => navigate('/upload')}>
          <UploadCloud size={14} /> New Analysis
        </button>
      </div>
      <hr className="gold-rule" />

      {/* KPI strip */}
      <div className="grid-4 mb-24 fade-up">
        <MetricCard label="Products Analysed" value={n} icon="📦" />
        <MetricCard label="Avg Growth" value={avgGrowth} suffix="%"
          color={+avgGrowth>=0 ? '#10B981':'#EF4444'} icon="📈" />
        <MetricCard label="Avg MAPE" value={avgMape} suffix="%"
          color={+avgMape<10?'#10B981':+avgMape<20?'#F59E0B':'#EF4444'} icon="🎯" />
        <MetricCard label="Total Profit" value={Number(totalProfit).toLocaleString()}
          color={+totalProfit>=0?'#10B981':'#EF4444'} icon="💰" />
      </div>

      {/* Accuracy overview */}
      <div className="card mb-24 fade-up fade-up-1">
        <div className="row-between mb-12">
          <div style={{ fontSize: 14, fontWeight: 600, color: '#E2E8F0' }}>
            Forecast Accuracy (MAPE %)
          </div>
          <div style={{ display:'flex', gap:16, fontSize:11, color:'#475569' }}>
            <span><span style={{color:'#10B981'}}>●</span> &lt;10% Excellent</span>
            <span><span style={{color:'#F59E0B'}}>●</span> &lt;20% Acceptable</span>
            <span><span style={{color:'#EF4444'}}>●</span> &gt;20% Poor</span>
          </div>
        </div>
        <div className="chart-wrap" style={{ padding:0, border:'none' }}>
          <AccuracyBar report={report} />
        </div>
      </div>

      {/* Product tabs */}
      <div className="section-label mb-8">Per-Product Detail</div>
      <div style={{ overflowX:'auto', paddingBottom:4 }}>
        <div style={{ display:'flex', gap:6, minWidth:'max-content' }}>
          {report.map((r,i) => (
            <button key={i} onClick={() => setActiveTab(i)}
              style={{
                padding:'8px 16px', borderRadius:8, border:'1px solid',
                fontSize:13, fontWeight:500, cursor:'pointer',
                background: activeTab===i ? '#1A1B2E' : 'transparent',
                color: activeTab===i ? '#818CF8' : '#64748B',
                borderColor: activeTab===i ? '#6366F144' : '#1E2530',
                transition:'all .15s', whiteSpace:'nowrap',
              }}>
              {r.Product}
            </button>
          ))}
        </div>
      </div>

      {/* Active product panel */}
      <div className="card mt-12 fade-up">
        {/* Header badges */}
        <div style={{ display:'flex', alignItems:'center', gap:10, flexWrap:'wrap', marginBottom:20 }}>
          <GradeBadge grade={row.Backtest_Grade || row.Grade || '?'} />
          <DecisionBadge decision={row.Decision || ''} />
          <RiskBadge risk={row.Risk_Level || ''} />
          <div style={{ marginLeft:'auto', fontSize:13, color:'#475569' }}>
            Confidence:{' '}
            <span style={{ color:'#E2E8F0', fontFamily:'DM Mono,monospace', fontWeight:500 }}>
              {row.Confidence_Score ?? '—'}
            </span>
          </div>
        </div>

        {/* Metrics row */}
        <div className="grid-5 mb-20">
          <MetricCard label="Predicted Demand" value={row.Predicted_Demand} />
          <MetricCard label="Growth"  value={row['Growth_%']} suffix="%"
            color={(row['Growth_%']??0)>=0?'#10B981':'#EF4444'} />
          <MetricCard label="MAPE"    value={row['MAPE_%']}   suffix="%"
            color={(row['MAPE_%']??0)<10?'#10B981':(row['MAPE_%']??0)<20?'#F59E0B':'#EF4444'} />
          <MetricCard label="R² Score" value={row.R2} />
          <MetricCard label="Profit"  value={row.Profit != null ? Number(row.Profit).toLocaleString() : '—'}
            color={(row.Profit??0)>=0?'#10B981':'#EF4444'} />
        </div>

        {/* Chart + Info */}
        <div className="results-chart-row" style={{ display:'grid', gridTemplateColumns:'1.6fr 1fr', gap:20 }}>
          <div>
            <div className="section-label mb-8">7-Day Forecast</div>
            <div className="chart-wrap">
              <ForecastChart
                predictions={row.Future_Preds || []}
                backtest={row['MAPE_%'] != null ? { Actual: row.Actual, Predicted: row.Predicted } : null}
              />
            </div>
          </div>

          <div>
            <div className="section-label mb-8">Accuracy Metrics</div>
            {[
              ['MAE',   row.MAE,         ''],
              ['RMSE',  row.RMSE,        ''],
              ['MAPE',  row['MAPE_%'],   '%'],
              ['SMAPE', row['SMAPE_%'],  '%'],
              ['WAPE',  row['WAPE_%'],   '%'],
              ['R²',    row.R2,          ''],
            ].map(([lbl, val, suf]) => (
              <div key={lbl} style={{
                display:'flex', justifyContent:'space-between',
                padding:'7px 0', borderBottom:'1px solid #161D27',
                fontSize:13,
              }}>
                <span style={{ color:'#64748B' }}>{lbl}</span>
                <span style={{ fontFamily:'DM Mono,monospace', color:'#E2E8F0', fontWeight:500 }}>
                  {val ?? '—'}{suf}
                </span>
              </div>
            ))}

            <div className="section-label mt-16 mb-8">Recommendations</div>
            {recs.map((r,i) => <Rec key={i} text={r} />)}
          </div>
        </div>

        {/* Expandable: Pricing */}
        <div style={{ marginTop:16 }}>
          <button
            className="btn btn-ghost btn-sm btn-full"
            style={{ justifyContent:'space-between' }}
            onClick={() => setExpanded(p => ({ ...p, price: !p.price }))}
          >
            <span>💰 Pricing & Elasticity Details</span>
            {expanded.price ? <ChevronUp size={14}/> : <ChevronDown size={14}/>}
          </button>
          {expanded.price && (
            <div className="card mt-8" style={{ background:'#07090F' }}>
              <div className="grid-4">
                <MetricCard label="Current Price"  value={row.Current_Price} />
                <MetricCard label="Optimal Price"  value={row.Optimal_Price} color="#F59E0B" />
                <MetricCard label="Elasticity"     value={row.Price_Elasticity} />
                <MetricCard label="Profit Margin"  value={row['Profit_Margin_%']} suffix="%" />
              </div>
            </div>
          )}
        </div>

        {/* Expandable: Reorder */}
        {row.Reorder && (
          <div style={{ marginTop:8 }}>
            <button
              className="btn btn-ghost btn-sm btn-full"
              style={{ justifyContent:'space-between' }}
              onClick={() => setExpanded(p => ({ ...p, reorder: !p.reorder }))}
            >
              <span>📦 Inventory & Reorder Details</span>
              {expanded.reorder ? <ChevronUp size={14}/> : <ChevronDown size={14}/>}
            </button>
            {expanded.reorder && (
              <div className="card mt-8" style={{ background:'#07090F' }}>
                <div className="grid-4">
                  {[
                    ['Daily Demand',     row.Reorder.Daily_Demand],
                    ['Lead Time Demand', row.Reorder.Lead_Time_Demand],
                    ['Safety Stock',     row.Reorder.Safety_Stock],
                    ['Reorder Point',    row.Reorder.Reorder_Point],
                  ].map(([l,v]) => <MetricCard key={l} label={l} value={v} />)}
                </div>
                <div style={{
                  marginTop:12, padding:'14px 18px',
                  background:'rgba(245,158,11,.06)',
                  border:'1px solid rgba(245,158,11,.2)',
                  borderRadius:10,
                  display:'flex', alignItems:'center', justifyContent:'space-between',
                }}>
                  <span style={{ fontSize:14, color:'#E2E8F0', fontWeight:500 }}>
                    Recommended Order Quantity
                  </span>
                  <span style={{
                    fontFamily:'DM Mono,monospace', fontSize:22, fontWeight:700,
                    color:'#F59E0B',
                  }}>
                    {row.Reorder.Recommended_Order} units
                  </span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Top drivers */}
        {row.Top_Drivers && (
          <div className="card mt-8" style={{ background:'#07090F' }}>
            <div className="section-label mb-8">🔍 Top Forecast Drivers (SHAP)</div>
            <div style={{ fontSize:13, color:'#94A3B8', lineHeight:1.6 }}>{row.Top_Drivers}</div>
          </div>
        )}
      </div>
    </div>
  )
}
