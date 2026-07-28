const BASE = 'http://localhost:8000'

export const getToken  = ()  => localStorage.getItem('sbr_token')
export const setToken  = (t) => localStorage.setItem('sbr_token', t)
export const clearToken= ()  => localStorage.removeItem('sbr_token')

const authH = () => ({ Authorization: `Bearer ${getToken()}` })

async function req(method, path, { body, form, file, public: pub } = {}) {
  const headers = pub ? {} : authH()
  let init = { method, headers }

  if (body) {
    init.headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(body)
  } else if (form) {
    // URLSearchParams for OAuth2 login
    init.body = new URLSearchParams(form)
  } else if (file) {
    init.body = file   // FormData
  }

  const res = await fetch(`${BASE}${path}`, init)
  const data = await res.json().catch(() => ({}))
  return { ok: res.ok, status: res.status, data }
}

// ── Auth ──
export const register = (username, email, password) =>
  req('POST', '/auth/register', { body: { username, email, password }, public: true })

export const login = (username, password) =>
  req('POST', '/auth/login', { form: { username, password }, public: true })

export const getMe = () => req('GET', '/auth/me')

// ── Analysis ──
export const submitAnalysis = (formData) =>
  req('POST', '/analyze', { file: formData })

// ── Jobs ──
export const pollJob   = (id) => req('GET', `/jobs/${id}`)
export const listJobs  = ()   => req('GET', '/jobs')

// ── Downloads (raw response for blob) ──
export const downloadFile = async (endpoint, path) => {
  const res = await fetch(`${BASE}${endpoint}?path=${encodeURIComponent(path)}`,
    { headers: authH() })
  if (!res.ok) return null
  return res.blob()
}
