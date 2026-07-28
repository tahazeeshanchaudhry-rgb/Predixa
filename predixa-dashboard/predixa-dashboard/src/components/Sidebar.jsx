import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  UploadCloud, BarChart2, Brain, Download,
  LogOut, ChevronRight, X
} from 'lucide-react'
import { useAuth, useJob } from '../App.jsx'

const NAV = [
  { path: '/upload',       icon: UploadCloud, label: 'New Analysis',         sub: 'Upload & configure' },
  { path: '/results',      icon: BarChart2,   label: 'Forecast Results',      sub: 'Charts & metrics' },
  { path: '/intelligence', icon: Brain,        label: 'Business Intelligence', sub: 'Decisions & reorder' },
  { path: '/downloads',    icon: Download,     label: 'Download Reports',      sub: 'PDF & Excel' },
]

const PLAN_COLORS = {
  free:    { color: '#F59E0B', bg: '#1C1000' },
  starter: { color: '#6366F1', bg: '#1E1B4B' },
  growth:  { color: '#10B981', bg: '#022C22' },
  pro:     { color: '#A78BFA', bg: '#1A1030' },
}

// Predixa two-tone wordmark SVG
const PredixaLogo = ({ size = 28 }) => (
  <svg
    width={Math.round(size * 5.2)}
    height={size}
    viewBox="0 0 145 28"
    xmlns="http://www.w3.org/2000/svg"
    style={{ display: 'block' }}
  >
    <text
      fontFamily="Georgia,'Times New Roman',serif"
      fontSize="24"
      fontWeight="700"
      fill="#FFFFFF"
      letterSpacing="-0.5"
      x="0"
      y="24"
    >
      Predi
    </text>
    <text
      fontFamily="Georgia,'Times New Roman',serif"
      fontSize="24"
      fontWeight="700"
      fill="#6366F1"
      letterSpacing="-0.5"
      x="82"
      y="24"
    >
      xa
    </text>
  </svg>
)

// Predixa icon (for favicon area in sidebar)
const PredixaIcon = () => (
  <svg width="32" height="32" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
    <rect width="64" height="64" rx="14" fill="#6366F1"/>
    <rect x="12" y="42" width="9"  height="10" rx="2.5" fill="white" opacity="0.45"/>
    <rect x="24" y="33" width="9"  height="19" rx="2.5" fill="white" opacity="0.7"/>
    <rect x="36" y="22" width="9"  height="30" rx="2.5" fill="white"/>
    <path d="M16 42 L28 33 L40 22" stroke="#A5B4FC" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
)

export default function Sidebar() {
  const navigate        = useNavigate()
  const { pathname }    = useLocation()
  const { user, logout }= useAuth()
  const { jobResult }   = useJob()
  const [open, setOpen] = useState(false)

  useEffect(() => { setOpen(false) }, [pathname])

  useEffect(() => {
    const handler = (e) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : ''
    return () => { document.body.style.overflow = '' }
  }, [open])

  const plan   = user?.plan || 'free'
  const pc     = PLAN_COLORS[plan] || PLAN_COLORS.free
  const limits = { free: 2, starter: 10, growth: 30, pro: '∞' }

  return (
    <>
      {/* Hamburger (mobile only) */}
      <button
        className={`hamburger ${open ? 'open' : ''}`}
        onClick={() => setOpen(v => !v)}
        aria-label="Toggle menu"
      >
        <span /><span /><span />
      </button>

      {/* Backdrop */}
      {open && (
        <div className="sidebar-backdrop" onClick={() => setOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`app-sidebar ${open ? 'mobile-open' : ''}`}
        style={{
          position: 'fixed', top: 0, left: 0, bottom: 0,
          width: 240,
          background: '#0A0D14',
          borderRight: '1px solid #1E2530',
          display: 'flex',
          flexDirection: 'column',
          zIndex: 99,
          overflowY: 'auto',
          overflowX: 'hidden',
        }}
      >
        {/* Logo */}
        <div style={{
          padding: '20px 18px 16px',
          borderBottom: '1px solid #1E2530',
          display: 'flex',
          alignItems: 'center',
          gap: 10,
        }}>
          <PredixaIcon />
          <div style={{ flex: 1, minWidth: 0 }}>
            <PredixaLogo size={22} />
            <div
              className="sidebar-tagline"
              style={{ fontSize: 9, color: '#334155', marginTop: 3, letterSpacing: '.04em' }}
            >
              Know what sells before it sells.
            </div>
          </div>
          <button
            onClick={() => setOpen(false)}
            style={{
              background: 'none', border: 'none',
              color: '#475569', cursor: 'pointer',
              padding: 4, borderRadius: 6,
              display: 'flex', alignItems: 'center',
              flexShrink: 0,
            }}
          >
            <X size={15} />
          </button>
        </div>

        {/* User badge */}
        {user && (
          <div style={{ padding: '12px 14px', borderBottom: '1px solid #161D27' }}>
            <div style={{
              background: '#111827',
              border: '1px solid #1E2530',
              borderRadius: 10,
              padding: '10px 12px',
            }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{
                    fontSize: 13, fontWeight: 600, color: '#E2E8F0',
                    overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                  }}>
                    {user.username}
                  </div>
                  <div style={{
                    fontSize: 10, color: '#475569', marginTop: 2,
                    overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                  }}>
                    {user.email}
                  </div>
                </div>
                <span style={{
                  fontSize: 9, fontWeight: 700,
                  padding: '2px 8px', borderRadius: 99,
                  background: pc.bg, color: pc.color,
                  letterSpacing: '.06em', textTransform: 'uppercase',
                  flexShrink: 0, marginLeft: 8,
                }}>
                  {plan}
                </span>
              </div>
              {/* Plan usage bar */}
              <div style={{ marginTop: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 3 }}>
                  <span style={{ fontSize: 9, color: '#334155' }}>Products used</span>
                  <span style={{ fontSize: 9, color: '#64748B', fontFamily: 'DM Mono,monospace' }}>
                    {jobResult?.products_analyzed ?? '—'} / {limits[plan] ?? '∞'}
                  </span>
                </div>
                <div style={{ background: '#1E2530', borderRadius: 3, height: 3 }}>
                  <div style={{
                    height: 3, borderRadius: 3,
                    background: 'linear-gradient(90deg,#6366F1,#818CF8)',
                    width: plan === 'pro' ? '25%' :
                      `${Math.min(((jobResult?.products_analyzed ?? 0) /
                        ({ free:2, starter:10, growth:30 }[plan] ?? 2)) * 100, 100)}%`,
                    transition: 'width .4s ease',
                  }} />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Nav */}
        <nav style={{ flex: 1, padding: '10px 10px' }}>
          <div style={{
            fontSize: 9, fontWeight: 600, color: '#334155',
            letterSpacing: '.1em', textTransform: 'uppercase',
            padding: '4px 8px 8px',
          }}>
            Navigation
          </div>

          {NAV.map(({ path, icon: Icon, label, sub }) => {
            const active = pathname === path
            return (
              <button
                key={path}
                onClick={() => { navigate(path); setOpen(false) }}
                style={{
                  display: 'flex', alignItems: 'center', gap: 10,
                  width: '100%', padding: '9px 10px',
                  borderRadius: 10, border: 'none',
                  background: active ? '#1A1B2E' : 'transparent',
                  cursor: 'pointer', marginBottom: 2,
                  transition: 'all .15s', textAlign: 'left',
                  borderLeft: active ? '2px solid #6366F1' : '2px solid transparent',
                }}
                onMouseEnter={e => { if (!active) e.currentTarget.style.background = '#111827' }}
                onMouseLeave={e => { if (!active) e.currentTarget.style.background = 'transparent' }}
              >
                <div style={{
                  width: 30, height: 30,
                  background: active ? 'rgba(99,102,241,.15)' : '#111827',
                  borderRadius: 8,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  flexShrink: 0,
                }}>
                  <Icon size={14} color={active ? '#6366F1' : '#475569'} strokeWidth={2} />
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{
                    fontSize: 13, fontWeight: 500,
                    color: active ? '#818CF8' : '#94A3B8',
                    whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
                  }}>
                    {label}
                  </div>
                  <div style={{ fontSize: 10, color: '#334155', marginTop: 1 }}>{sub}</div>
                </div>
                {active && <ChevronRight size={11} color="#6366F1" />}
              </button>
            )
          })}
        </nav>

        {/* Status + Logout */}
        <div style={{ padding: '10px 10px 18px', borderTop: '1px solid #1E2530' }}>
          <div style={{
            background: '#0F172A', borderRadius: 8, padding: '7px 12px',
            display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8,
            border: '1px solid #1E2A45',
          }}>
            <div style={{
              width: 7, height: 7, borderRadius: '50%',
              background: '#10B981',
              animation: 'pulseDot 1.6s infinite',
              flexShrink: 0,
            }} />
            <span style={{ fontSize: 11, color: '#10B981', fontWeight: 500 }}>API Connected</span>
            <span style={{ fontSize: 9, color: '#065F46', marginLeft: 'auto' }}>v3.0</span>
          </div>

          <button
            onClick={() => { logout(); setOpen(false) }}
            style={{
              display: 'flex', alignItems: 'center', gap: 10,
              width: '100%', padding: '9px 12px',
              borderRadius: 8, border: '1px solid #200000',
              background: 'transparent', cursor: 'pointer',
              color: '#EF4444', fontSize: 13, fontWeight: 500,
              transition: 'background .15s',
            }}
            onMouseEnter={e => e.currentTarget.style.background = '#200000'}
            onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
          >
            <LogOut size={14} />
            Sign Out
          </button>
        </div>
      </aside>
    </>
  )
}
