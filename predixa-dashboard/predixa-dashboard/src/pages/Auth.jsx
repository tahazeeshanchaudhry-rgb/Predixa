import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, EyeOff, ArrowRight } from 'lucide-react'
import { login, register, setToken, getMe } from '../api.js'
import { useAuth, useToast } from '../App.jsx'

// Predixa icon
const PredixaIcon = () => (
  <svg width="56" height="56" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
    <rect width="64" height="64" rx="16" fill="#6366F1"/>
    <rect x="12" y="42" width="9"  height="10" rx="2.5" fill="white" opacity="0.45"/>
    <rect x="24" y="33" width="9"  height="19" rx="2.5" fill="white" opacity="0.7"/>
    <rect x="36" y="22" width="9"  height="30" rx="2.5" fill="white"/>
    <path d="M16 42 L28 33 L40 22" stroke="#A5B4FC" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
)

// Predixa wordmark
const PredixaWordmark = ({ size = 36 }) => (
  <svg
    width={Math.round(size * 4.2)}
    height={size}
    viewBox="0 0 151 36"
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'block', margin: '0 auto' }}
  >
    <text fontFamily="Georgia,'Times New Roman',serif" fontSize="30" fontWeight="700"
      fill="#FFFFFF" letterSpacing="-0.8" x="0" y="30">Predi</text>
    <text fontFamily="Georgia,'Times New Roman',serif" fontSize="30" fontWeight="700"
      fill="#6366F1" letterSpacing="-0.8" x="103" y="30">xa</text>
  </svg>
)

export default function Auth() {
  const { setUser }   = useAuth()
  const toast         = useToast()
  const navigate      = useNavigate()

  const [tab,   setTab]  = useState('login')
  const [lu,    setLu]   = useState('')
  const [lp,    setLp]   = useState('')
  const [lpv,   setLpv]  = useState(false)
  const [lload, setLload]= useState(false)
  const [ru,    setRu]   = useState('')
  const [re,    setRe]   = useState('')
  const [rp,    setRp]   = useState('')
  const [rpv,   setRpv]  = useState(false)
  const [rload, setRload]= useState(false)

  async function doLogin(e) {
    e.preventDefault()
    if (!lu || !lp) return toast('Please fill in all fields', 'error')
    setLload(true)
    const { ok, data } = await login(lu, lp)
    if (ok) {
      setToken(data.access_token)
      const me = await getMe()
      if (me.ok) { setUser(me.data); navigate('/upload') }
    } else {
      toast(data?.detail || 'Login failed', 'error')
    }
    setLload(false)
  }

  async function doRegister(e) {
    e.preventDefault()
    if (!ru || !re || !rp) return toast('Please fill in all fields', 'error')
    if (rp.length < 8)    return toast('Password must be at least 8 characters', 'error')
    setRload(true)
    const { ok, data } = await register(ru, re, rp)
    if (ok) {
      toast('Account created! Sign in now.', 'success')
      setTab('login'); setLu(ru)
    } else {
      toast(data?.detail || 'Registration failed', 'error')
    }
    setRload(false)
  }

  const strengthColor = rp.length === 0 ? '#1E2530'
    : rp.length < 4  ? '#EF4444'
    : rp.length < 8  ? '#F59E0B'
    : rp.length < 12 ? '#6366F1'
    : '#10B981'

  const strengthLabel = rp.length === 0 ? ''
    : rp.length < 4  ? 'Weak'
    : rp.length < 8  ? 'Fair'
    : rp.length < 12 ? 'Good'
    : 'Strong'

  return (
    <div style={{
      minHeight: '100vh',
      background: '#07090F',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: 24,
      position: 'relative',
      overflow: 'hidden',
    }}>
      {/* Background glow */}
      <div style={{
        position: 'absolute', top: '25%', left: '50%',
        transform: 'translate(-50%,-50%)',
        width: 600, height: 300,
        background: 'radial-gradient(ellipse,rgba(99,102,241,.08) 0%,transparent 70%)',
        pointerEvents: 'none',
      }} />
      {/* Grid pattern */}
      <div style={{
        position: 'absolute', inset: 0,
        backgroundImage: 'linear-gradient(#1E253008 1px,transparent 1px),linear-gradient(90deg,#1E253008 1px,transparent 1px)',
        backgroundSize: '40px 40px',
        pointerEvents: 'none',
      }} />

      <div style={{ width: '100%', maxWidth: 420, position: 'relative' }}>
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <div style={{ marginBottom: 16, display: 'inline-block' }}>
            <PredixaIcon />
          </div>
          <div style={{ marginBottom: 8 }}>
            <PredixaWordmark size={36} />
          </div>
          <div style={{ fontSize: 13, color: '#475569', marginTop: 8 }}>
            Know what sells before it sells.
          </div>
        </div>

        {/* Card */}
        <div style={{
          background: '#0D1117',
          border: '1px solid #1E2530',
          borderRadius: 20,
          overflow: 'hidden',
          boxShadow: '0 24px 64px rgba(0,0,0,.5)',
        }}>
          {/* Tabs */}
          <div style={{ display: 'flex', borderBottom: '1px solid #1E2530', background: '#0A0D14' }}>
            {['login','register'].map(t => (
              <button key={t}
                onClick={() => setTab(t)}
                style={{
                  flex: 1, padding: '14px',
                  border: 'none', background: 'transparent', cursor: 'pointer',
                  fontSize: 14, fontWeight: 500,
                  color: tab === t ? '#818CF8' : '#475569',
                  borderBottom: tab === t ? '2px solid #6366F1' : '2px solid transparent',
                  transition: 'all .15s',
                  fontFamily: 'DM Sans,sans-serif',
                }}>
                {t === 'login' ? 'Sign In' : 'Create Account'}
              </button>
            ))}
          </div>

          <div style={{ padding: 28 }}>
            {tab === 'login' ? (
              <form onSubmit={doLogin}>
                <div className="field">
                  <label className="field-label">Username or Email</label>
                  <input className="input" value={lu}
                    onChange={e => setLu(e.target.value)}
                    placeholder="Enter your username" autoFocus />
                </div>
                <div className="field">
                  <label className="field-label">Password</label>
                  <div style={{ position: 'relative' }}>
                    <input className="input" type={lpv ? 'text' : 'password'}
                      value={lp} onChange={e => setLp(e.target.value)}
                      placeholder="••••••••" style={{ paddingRight: 40 }} />
                    <button type="button" onClick={() => setLpv(v => !v)}
                      style={{
                        position: 'absolute', right: 12, top: '50%',
                        transform: 'translateY(-50%)',
                        border: 'none', background: 'none',
                        color: '#475569', cursor: 'pointer', padding: 0,
                      }}>
                      {lpv ? <EyeOff size={15}/> : <Eye size={15}/>}
                    </button>
                  </div>
                </div>
                <button className="btn btn-primary btn-full btn-lg"
                  type="submit" disabled={lload} style={{ marginTop: 8 }}>
                  {lload ? 'Signing in…' : <><span>Sign In</span><ArrowRight size={16}/></>}
                </button>
              </form>
            ) : (
              <form onSubmit={doRegister}>
                <div className="field">
                  <label className="field-label">Username</label>
                  <input className="input" value={ru}
                    onChange={e => setRu(e.target.value)}
                    placeholder="Choose a username" autoFocus />
                </div>
                <div className="field">
                  <label className="field-label">Email</label>
                  <input className="input" type="email" value={re}
                    onChange={e => setRe(e.target.value)}
                    placeholder="your@email.com" />
                </div>
                <div className="field">
                  <label className="field-label">Password</label>
                  <div style={{ position: 'relative' }}>
                    <input className="input" type={rpv ? 'text' : 'password'}
                      value={rp} onChange={e => setRp(e.target.value)}
                      placeholder="Min. 8 characters" style={{ paddingRight: 40 }} />
                    <button type="button" onClick={() => setRpv(v => !v)}
                      style={{
                        position: 'absolute', right: 12, top: '50%',
                        transform: 'translateY(-50%)',
                        border: 'none', background: 'none',
                        color: '#475569', cursor: 'pointer', padding: 0,
                      }}>
                      {rpv ? <EyeOff size={15}/> : <Eye size={15}/>}
                    </button>
                  </div>
                  {rp && (
                    <div style={{ marginTop: 6 }}>
                      <div style={{ display: 'flex', gap: 4 }}>
                        {[0,1,2,3].map(i => (
                          <div key={i} style={{
                            flex: 1, height: 3, borderRadius: 2,
                            background: rp.length > i*2+1 ? strengthColor : '#1E2530',
                            transition: 'background .2s',
                          }}/>
                        ))}
                      </div>
                      <div style={{ fontSize: 10, color: strengthColor, marginTop: 4 }}>
                        {strengthLabel}
                      </div>
                    </div>
                  )}
                </div>
                <button className="btn btn-primary btn-full btn-lg"
                  type="submit" disabled={rload} style={{ marginTop: 8 }}>
                  {rload ? 'Creating account…' : <><span>Create Account</span><ArrowRight size={16}/></>}
                </button>
              </form>
            )}

            <div style={{ textAlign: 'center', marginTop: 20, fontSize: 12, color: '#334155' }}>
              🔒 Secured with JWT · Data encrypted at rest
            </div>
          </div>
        </div>

        {/* Feature pills */}
        <div style={{ display: 'flex', gap: 8, justifyContent: 'center', marginTop: 20, flexWrap: 'wrap' }}>
          {[
            '🤖 3-Model Ensemble',
            '📊 SHAP Explainability',
            '💰 Price Optimization',
            '🎯 Backtest Accuracy',
          ].map(f => (
            <span key={f} style={{
              fontSize: 11, color: '#475569', background: '#0D1117',
              border: '1px solid #1E2530', borderRadius: 99, padding: '4px 12px',
            }}>{f}</span>
          ))}
        </div>
      </div>
    </div>
  )
}
