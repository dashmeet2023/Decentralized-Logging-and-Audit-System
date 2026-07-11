import { useState, useEffect, useRef, useCallback } from 'react'
import { api } from './api'

/**
 * Hook: poll an async fn on an interval, return { data, loading, error, refresh }
 */
export function usePolling(fn, intervalMs = 10000, deps = []) {
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState(null)
  const mountedRef            = useRef(true)

  const run = useCallback(async () => {
    try {
      const result = await fn()
      if (mountedRef.current) { setData(result); setError(null) }
    } catch (e) {
      if (mountedRef.current) setError(e.message)
    } finally {
      if (mountedRef.current) setLoading(false)
    }
  }, deps) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    mountedRef.current = true
    run()
    const id = setInterval(run, intervalMs)
    return () => { mountedRef.current = false; clearInterval(id) }
  }, [run, intervalMs])

  return { data, loading, error, refresh: run }
}

/**
 * Hook: status bar polling every 10s
 */
export function useStatus() {
  return usePolling(() => api.status(), 10_000, [])
}
