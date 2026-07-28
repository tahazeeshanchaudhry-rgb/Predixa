import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle, Circle, Loader, XCircle, RefreshCw } from 'lucide-react'
import { pollJob } from '../api.js'
import { useJob, useToast } from '../App.jsx'

const STEPS = [
  { icon: '📂', label: 'Loading & validating data',              sub: 'Parsing dates, checking columns, interpolating gaps' },
  { icon: '⚙️', label: 'Engineering features',                    sub: 'Lags, Fourier terms, STL decomposition, cross-product correlations' },
  { icon: '🤖', label: 'Training XGBoost + LightGBM + CatBoost', sub: 'Adaptive hyperparameter search with time-series CV' },
  { icon: '🎯', label: 'Generating 7-day forecasts',             sub: 'Walk-forward recursive prediction with ensemble blending' },
  { icon: '📊', label: 'Running backtest accuracy',              sub: 'Holdout test + rolling window stability check' },
  { icon: '🔍', label: 'Generating SHAP explanations',           sub: 'Feature importance & beeswarm plots per product' },
  { icon: '💰', label: 'Computing business metrics',             sub: 'Elasticity, pricing, reorder quantities, risk scoring' },
  { icon: '📄', label: 'Building PDF & Excel reports',           sub: 'Formatted output with conditional colour coding' },
]

export default function Progress() {
  const navigate         = useNavigate()
  const { jobId, setJobResult } = useJob()
  const toast            = useToast()
  const [poll, setPoll]  = useState(0)
  const [error, setError]= useState(null)

  const stepIdx  = Math.min(poll, STEPS.length - 1)
  const progress = Math.min(8 + poll * 11, 92)

  useEffect(() => {
    if (!jobId) { navigate('/upload'); return }

    const timer = setTimeout(async () => {
      const { ok, status, data } = await pollJob(jobId)

      if (!ok && status !== 202) {
        setError(data?.error || 'Pipeline failed. Check api.log for details.')
        return
      }

      if (status === 200) {
        setJobResult(data)
        toast('Analysis complete!', 'success')
        navigate('/results')
        return
      }

      if (status === 202) {
        setPoll(p => p + 1)
      }

      if (status === 500) {
        setError(data?.error || 'An error occurred in the pipeline.')
      }
    }, 7000)

    return () => clearTimeout(timer)
  }, [poll, jobId])

  if (error) return (
    <div className="fade-up" style={{ maxWidth: 540, margin: '60px auto', textAlign: 'center' }}>
      <div style={{ fontSize: 48, marginBottom: 16 }}>💥</div>
      <div style={{
        fontFamily: 'Playfair Display,serif',
        fontSize: '1.5rem', fontWeight: 700, color: '#EF4444', marginBottom: 12,
      }}>Pipeline Failed</div>
      <div className="card" style={{
        background: '#200000', border: '1px solid rgba(239,68,68,.3)',
        textAlign: 'left', marginBottom: 24,
      }}>
        <div style={{ fontFamily: 'DM Mono,monospace', fontSize: 12, color: '#EF4444',
                      whiteSpace: 'pre-wrap', maxHeight: 200, overflowY: 'auto' }}>
          {error}
        </div>
      </div>
      <button className="btn btn-ghost" onClick={() => navigate('/upload')}>
        <RefreshCw size={14} /> Try Again
      </button>
    </div>
  )

  return (
    <div className="fade-up">
      <div className="page-title">Analysis Running</div>
      <div className="page-sub">Training models and generating forecasts</div>
      <hr className="gold-rule" />

      <div style={{ maxWidth: 600, margin: '0 auto' }}>

        {/* Job ID */}
        <div className="card" style={{ textAlign: 'center', padding: '24px', marginBottom: 20 }}>
          <div style={{ fontSize: 12, color: '#475569', marginBottom: 8 }}>Job ID</div>
          <div style={{
            fontFamily: 'DM Mono,monospace', fontSize: 18, color: '#818CF8',
            background: '#1E1B4B', padding: '8px 24px',
            borderRadius: 8, display: 'inline-block',
            border: '1px solid rgba(99,102,241,.2)',
          }}>
            {jobId}
          </div>
          <div style={{ fontSize: 12, color: '#334155', marginTop: 12 }}>
            This usually takes 3–10 minutes · Do not close this tab
          </div>
        </div>

        {/* Progress bar */}
        <div style={{ marginBottom: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between',
                        marginBottom: 8, fontSize: 12, color: '#475569' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className="pulse-dot" />
              {STEPS[stepIdx].label}…
            </span>
            <span style={{ fontFamily: 'DM Mono,monospace', color: '#F59E0B' }}>{progress}%</span>
          </div>
          <div className="progress-wrap" style={{ height: 7, borderRadius: 4 }}>
            <div className="progress-bar" style={{ width: `${progress}%` }} />
          </div>
        </div>

        {/* Steps list */}
        <div className="card" style={{ padding: '8px 20px' }}>
          {STEPS.map((step, i) => {
            const done    = i < stepIdx
            const active  = i === stepIdx
            const pending = i > stepIdx
            return (
              <div key={i} className="step-item" style={{
                color: done ? '#10B981' : active ? '#E2E8F0' : '#334155',
              }}>
                <div className="step-icon">
                  {done    ? <CheckCircle size={16} color="#10B981" />
                  : active ? <Loader size={16} color="#F59E0B"
                               style={{ animation: 'spin 1s linear infinite' }} />
                  :          <Circle size={16} color="#1E2530" />}
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: active ? 500 : 400 }}>
                    {step.icon} {step.label}
                  </div>
                  {active && (
                    <div style={{ fontSize: 11, color: '#475569', marginTop: 3 }}>
                      {step.sub}
                    </div>
                  )}
                </div>
                {done && (
                  <span style={{ fontSize: 10, color: '#10B981',
                                 background: '#022C22', padding: '2px 8px',
                                 borderRadius: 99 }}>Done</span>
                )}
              </div>
            )
          })}
        </div>

        {/* Tips */}
        <div className="card mt-16" style={{ background: 'rgba(245,158,11,.04)',
                                              border: '1px solid rgba(245,158,11,.12)' }}>
          <div style={{ fontSize: 12, color: '#92400E', fontWeight: 600, marginBottom: 8 }}>
            💡 What's happening
          </div>
          <div style={{ fontSize: 12, color: '#78350F', lineHeight: 1.7 }}>
            Your data is being processed by an ensemble of XGBoost, LightGBM, and CatBoost models.
            Each model is tuned with time-series cross-validation. The final forecast blends all
            three using R² performance weights.
          </div>
        </div>
      </div>

      <style>{`
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}
