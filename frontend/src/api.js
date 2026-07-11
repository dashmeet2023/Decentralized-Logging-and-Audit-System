// Central API layer
//
// Development  → Vite proxies `/api/*` to http://localhost:8000/*
// Production   → VITE_API_URL is baked in at build time (set in Render env vars)
//                e.g. VITE_API_URL=https://auditchain-api.onrender.com
//
// In dev VITE_API_URL is undefined → use '/api' so the proxy kicks in.
// In prod VITE_API_URL is set      → call the backend URL directly (no prefix needed).

let API_URL = import.meta.env.VITE_API_URL ?? ''
if (API_URL && !API_URL.startsWith('http')) {
  API_URL = 'https://' + API_URL
}
// When VITE_API_URL is set we call `${API_URL}/logs` directly.
// When it is not set (dev) we call `/api/logs` and Vite proxies it.
const BASE = API_URL || '/api'

async function apiFetch(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // GET /logs — paginated list with optional filters
  getLogs: ({ page = 1, pageSize = 20, actor = '', action = '' } = {}) => {
    const p = new URLSearchParams({ page, page_size: pageSize })
    if (actor)  p.set('actor', actor)
    if (action) p.set('action', action)
    return apiFetch(`/logs?${p}`)
  },

  // GET /logs/{index}
  getLog: (index) => apiFetch(`/logs/${index}`),

  // POST /logs
  createLog: (payload) =>
    apiFetch('/logs', { method: 'POST', body: JSON.stringify(payload) }),

  // GET /logs/verify
  verify: () => apiFetch('/logs/verify'),

  // GET /logs/status
  status: () => apiFetch('/logs/status'),
}
