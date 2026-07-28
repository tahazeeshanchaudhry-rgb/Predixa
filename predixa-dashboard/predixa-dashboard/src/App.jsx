import { createContext, useContext, useState, useCallback, useEffect } from 'react'
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import { getToken, clearToken, getMe } from './api.js'
import Sidebar from './components/Sidebar.jsx'
import Auth       from './pages/Auth.jsx'
import Upload     from './pages/Upload.jsx'
import Progress   from './pages/Progress.jsx'
import Results    from './pages/Results.jsx'
import Intelligence from './pages/Intelligence.jsx'
import Downloads  from './pages/Downloads.jsx'

// ── Auth Context ──────────────────────────────
export const AuthCtx  = createContext(null)
export const ToastCtx = createContext(null)
export const JobCtx   = createContext(null)

export const useAuth  = () => useContext(AuthCtx)
export const useToast = () => useContext(ToastCtx)
export const useJob   = () => useContext(JobCtx)

// ── Protected Route ───────────────────────────
function Protected({ children }) {
  const { user } = useAuth()
  return user ? children : <Navigate to="/auth" replace />
}

// ── Shell (sidebar + content) ─────────────────
function Shell({ children }) {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="main-content">{children}</div>
    </div>
  )
}

// ── Toast Component ───────────────────────────
function Toasts({ items }) {
  return (
    <div className="toast-wrap">
      {items.map(t => (
        <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>
      ))}
    </div>
  )
}

// ── App ───────────────────────────────────────
export default function App() {
  const [user,      setUser]   = useState(null)
  const [loading,   setLoading]= useState(true)
  const [toasts,    setToasts] = useState([])
  const [jobId,     setJobId]  = useState(null)
  const [jobResult, setJobResult] = useState(null)

  // Restore session on reload
  useEffect(() => {
    if (getToken()) {
      getMe().then(({ ok, data }) => {
        if (ok) setUser(data)
        else    clearToken()
        setLoading(false)
      })
    } else {
      setLoading(false)
    }
  }, [])

  const logout = useCallback(() => {
    clearToken()
    setUser(null)
    setJobId(null)
    setJobResult(null)
  }, [])

  const toast = useCallback((msg, type = 'info', ms = 3500) => {
    const id = Date.now()
    setToasts(p => [...p, { id, msg, type }])
    setTimeout(() => setToasts(p => p.filter(t => t.id !== id)), ms)
  }, [])

  if (loading) return (
    <div style={{ display:'flex', alignItems:'center', justifyContent:'center',
                  height:'100vh', background:'#07090F', color:'#6366F1',
                  fontFamily:'DM Sans,sans-serif', fontSize:'14px', gap:'10px' }}>
      <span style={{ animation:'pulseDot 1.2s infinite' }}>⚙</span>
      Loading…
    </div>
  )

  return (
    <AuthCtx.Provider value={{ user, setUser, logout }}>
      <ToastCtx.Provider value={toast}>
        <JobCtx.Provider value={{ jobId, setJobId, jobResult, setJobResult }}>
          <Routes>
            <Route path="/auth" element={
              user ? <Navigate to="/upload" replace /> : <Auth />
            } />

            <Route path="/upload" element={
              <Protected><Shell><Upload /></Shell></Protected>
            } />
            <Route path="/progress" element={
              <Protected><Shell><Progress /></Shell></Protected>
            } />
            <Route path="/results" element={
              <Protected><Shell><Results /></Shell></Protected>
            } />
            <Route path="/intelligence" element={
              <Protected><Shell><Intelligence /></Shell></Protected>
            } />
            <Route path="/downloads" element={
              <Protected><Shell><Downloads /></Shell></Protected>
            } />

            <Route path="*" element={
              <Navigate to={user ? '/upload' : '/auth'} replace />
            } />
          </Routes>

          <Toasts items={toasts} />
        </JobCtx.Provider>
      </ToastCtx.Provider>
    </AuthCtx.Provider>
  )
}
