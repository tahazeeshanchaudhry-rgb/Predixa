import { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { UploadCloud, FileText, X, Settings, Globe, TrendingUp, Cpu, Zap, AlertCircle } from 'lucide-react'
import { submitAnalysis } from '../api.js'
import { useAuth, useToast, useJob } from '../App.jsx'

const COUNTRIES = [
  { code: '', label: 'No holidays' },
  { code: 'PK', label: '🇵🇰 Pakistan' },
  { code: 'US', label: '🇺🇸 United States' },
  { code: 'GB', label: '🇬🇧 United Kingdom' },
  { code: 'IN', label: '🇮🇳 India' },
  { code: 'AE', label: '🇦🇪 UAE' },
  { code: 'SA', label: '🇸🇦 Saudi Arabia' },
  { code: 'DE', label: '🇩🇪 Germany' },
  { code: 'FR', label: '🇫🇷 France' },
  { code: 'CA', label: '🇨🇦 Canada' },
  { code: 'AU', label: '🇦🇺 Australia' },
]

export default function Upload() {
  const { user }             = useAuth()
  const toast                = useToast()
  const { setJobId, setJobResult } = useJob()
  const navigate             = useNavigate()
  const fileRef              = useRef()

  const [file,          setFile]          = useState(null)
  const [drag,          setDrag]          = useState(false)
  const [clientName,    setClientName]    = useState('')
  const [country,       setCountry]       = useState('')
  const [trends,        setTrends]        = useState('')
  const [enableShap,    setEnableShap]    = useState(true)
  const [enableAcc,     setEnableAcc]     = useState(true)
  const [forceRetrain,  setForceRetrain]  = useState(false)
  const [loading,       setLoading]       = useState(false)

  function onDrop(e) {
    e.preventDefault(); setDrag(false)
    const f = e.dataTransfer.files[0]
    if (f && (f.name.endsWith('.csv') || f.name.endsWith('.xlsx'))) setFile(f)
    else toast('Please upload a CSV or Excel file', 'error')
  }

  function onPick(e) {
    const f = e.target.files[0]
    if (f) setFile(f)
  }

  async function submit() {
    if (!file)             return toast('Please upload a file', 'error')
    if (!clientName.trim()) return toast('Please enter a client name', 'error')

    setLoading(true)
    const fd = new FormData()
    fd.append('file',             file)
    fd.append('client_name',      clientName.trim())
    fd.append('country_code',     country)
    fd.append('trends_keywords',  trends)
    fd.append('enable_shap',      enableShap)
    fd.append('enable_accuracy',  enableAcc)
    fd.append('force_retrain',    forceRetrain)

    const { ok, data } = await submitAnalysis(fd)
    setLoading(false)

    if (ok) {
      setJobId(data.job_id)
      setJobResult(null)
      navigate('/progress')
    } else {
      toast(data?.detail || 'Failed to start analysis', 'error')
    }
  }

  const plan   = user?.plan || 'free'
  const limits = { free: 2, starter: 10, growth: 30, pro: '∞' }
  const ready  = file && clientName.trim()

  return (
    <div className="fade-up">
      <div className="page-title">New Analysis</div>
      <div className="page-sub">Upload your sales data and configure the forecast</div>
      <hr className="gold-rule" />

      <div className="upload-grid" style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 24 }}>

        {/* LEFT: Upload + client */}
        <div>
          {/* Drop zone */}
          <div className="section-label">Sales File</div>
          <div
            className={`drop-zone${drag ? ' drag' : ''}`}
            onClick={() => fileRef.current?.click()}
            onDragOver={e => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={onDrop}
          >
            <input ref={fileRef} type="file" accept=".csv,.xlsx"
              style={{ display: 'none' }} onChange={onPick} />
            {file ? (
              <>
                <div style={{ fontSize: 32, marginBottom: 10 }}>📄</div>
                <div style={{ fontSize: 14, fontWeight: 600, color: '#E2E8F0' }}>{file.name}</div>
                <div style={{ fontSize: 12, color: '#475569', marginTop: 4 }}>
                  {(file.size / 1024).toFixed(1)} KB · Click to change
                </div>
                <button
                  onClick={e => { e.stopPropagation(); setFile(null) }}
                  style={{
                    marginTop: 12, border: 'none', background: 'rgba(239,68,68,.12)',
                    color: '#EF4444', borderRadius: 6, padding: '5px 12px',
                    fontSize: 12, cursor: 'pointer', display: 'inline-flex',
                    alignItems: 'center', gap: 5,
                  }}>
                  <X size={12} /> Remove
                </button>
              </>
            ) : (
              <>
                <div className="drop-zone-icon"><UploadCloud size={36} color="#F59E0B" /></div>
                <div className="drop-zone-text">Drop your CSV or Excel file here</div>
                <div className="drop-zone-sub">or click to browse · .csv and .xlsx supported</div>
              </>
            )}
          </div>

          {/* Format guide */}
          <div className="card mt-12">
            <div className="section-label"><FileText size={12} style={{display:'inline',marginRight:5}}/>Required Format</div>
            <div style={{
              background: '#07090F', borderRadius: 8, padding: '10px 14px',
              fontFamily: 'DM Mono,monospace', fontSize: 12, color: '#475569',
              lineHeight: 1.9, marginTop: 8,
            }}>
              <span style={{ color: '#F59E0B' }}>Date</span>,{' '}
              <span style={{ color: '#10B981' }}>ProductA</span>,{' '}
              <span style={{ color: '#3B82F6' }}>PriceA</span>,{' '}
              <span style={{ color: '#A78BFA' }}>CostA</span><br />
              <span style={{ color: '#F59E0B' }}>2024-01-01</span>,{' '}
              <span style={{ color: '#10B981' }}>45</span>,{' '}
              <span style={{ color: '#3B82F6' }}>120</span>,{' '}
              <span style={{ color: '#A78BFA' }}>80</span>
              <div style={{ color: '#334155', marginTop: 6, fontFamily: 'DM Sans,sans-serif', fontSize: 11 }}>
                ↳ One row per day · Sorted oldest → newest · Min. 30 rows
              </div>
            </div>
          </div>

          {/* Client name */}
          <div className="mt-16">
            <div className="field">
              <label className="field-label">Client / Project Name</label>
              <input
                className="input"
                value={clientName}
                onChange={e => setClientName(e.target.value)}
                placeholder="e.g. Ahmed Traders"
              />
            </div>
          </div>
        </div>

        {/* RIGHT: Config */}
        <div>
          <div className="section-label"><Settings size={12} style={{display:'inline',marginRight:5}}/>Configuration</div>

          {/* Country */}
          <div className="field">
            <label className="field-label"><Globe size={11} style={{display:'inline',marginRight:5}}/>Country (Public Holidays)</label>
            <select className="select" value={country} onChange={e => setCountry(e.target.value)}>
              {COUNTRIES.map(c => (
                <option key={c.code} value={c.code}>{c.label}</option>
              ))}
            </select>
          </div>

          {/* Trends */}
          <div className="field">
            <label className="field-label"><TrendingUp size={11} style={{display:'inline',marginRight:5}}/>Google Trends Keywords</label>
            <input
              className="input"
              value={trends}
              onChange={e => setTrends(e.target.value)}
              placeholder="sugar, rice, cooking oil  (one per product)"
            />
            <div style={{ fontSize: 11, color: '#475569', marginTop: 5 }}>
              Comma-separated · Leave blank to skip
            </div>
          </div>

          {/* Toggles */}
          <div className="card mt-4">
            <div className="section-label"><Cpu size={11} style={{display:'inline',marginRight:5}}/>Analysis Options</div>
            {[
              { key: 'shap',    val: enableShap,   set: setEnableShap,   label: 'SHAP Explainability', sub: 'Feature importance charts per product' },
              { key: 'acc',     val: enableAcc,    set: setEnableAcc,    label: 'Backtest Accuracy',    sub: 'Holdout test + rolling window check' },
              { key: 'retrain', val: forceRetrain, set: setForceRetrain, label: 'Force Retrain',        sub: 'Ignore model cache, retrain all' },
            ].map(t => (
              <div key={t.key} className="toggle-row">
                <div>
                  <div className="toggle-label">{t.label}</div>
                  <div className="toggle-sub">{t.sub}</div>
                </div>
                <button className={`toggle ${t.val ? 'on' : ''}`} onClick={() => t.set(v => !v)} />
              </div>
            ))}
          </div>

          {/* Plan badge */}
          <div className="card mt-12">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div>
                <div style={{ fontSize: 13, fontWeight: 600, color: '#E2E8F0' }}>Your Plan</div>
                <div style={{ fontSize: 11, color: '#475569', marginTop: 2 }}>
                  Analyse up to{' '}
                  <span style={{ color: '#F59E0B', fontWeight: 600 }}>{limits[plan]}</span>{' '}
                  products per run
                </div>
              </div>
              <span style={{
                fontSize: 11, fontWeight: 700,
                padding: '4px 14px', borderRadius: 99,
                background: '#1E1B4B', color: '#818CF8',
                letterSpacing: '.06em', textTransform: 'uppercase',
              }}>{plan}</span>
            </div>
            {plan === 'free' && (
              <div style={{
                marginTop: 10, padding: '8px 12px',
                background: 'rgba(245,158,11,.06)',
                border: '1px solid rgba(245,158,11,.15)',
                borderRadius: 8, fontSize: 12, color: '#92400E',
                display: 'flex', alignItems: 'center', gap: 8,
              }}>
                <AlertCircle size={13} color="#6366F1" />
                Free plan: 2 products max · Upgrade to analyse more
              </div>
            )}
          </div>

          {/* Run button */}
          <button
            className="btn btn-primary btn-full btn-lg"
            style={{ marginTop: 20 }}
            disabled={!ready || loading}
            onClick={submit}
          >
            {loading ? (
              <>⚙ Submitting…</>
            ) : (
              <><Zap size={16} /> Run Analysis</>
            )}
          </button>

          {!ready && (
            <div style={{ textAlign: 'center', fontSize: 12, color: '#334155', marginTop: 10 }}>
              Upload a file and enter a client name to continue
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
