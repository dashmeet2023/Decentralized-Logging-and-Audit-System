import { useState, useCallback } from 'react'
import './LogFeed.css'
import { usePolling } from '../hooks'
import { api } from '../api'

const PAGE_SIZE = 15

function shortHash(h) {
  if (!h || h === '0'.repeat(64)) return null
  return h.slice(0, 8) + '…' + h.slice(-6)
}

function ActionBadge({ action }) {
  const colors = {
    CREATE: '#22d3a4', DELETE: '#ff4d6a', UPDATE: '#f5a623',
    READ:   '#6398ff', APPROVE: '#9b6bff', REJECT: '#ff4d6a',
  }
  const color = colors[action?.toUpperCase()] || 'var(--text-secondary)'
  return (
    <span className="action-badge" style={{
      color,
      background: color + '18',
      borderColor: color + '44',
    }}>
      {action}
    </span>
  )
}

export default function LogFeed({ onEntryCreated }) {
  const [page, setPage]       = useState(1)
  const [actorFilter, setActor]   = useState('')
  const [actionFilter, setAction] = useState('')
  const [pendingActor, setPendingActor]   = useState('')
  const [pendingAction, setPendingAction] = useState('')

  const fetchLogs = useCallback(
    () => api.getLogs({ page, pageSize: PAGE_SIZE, actor: actorFilter, action: actionFilter }),
    [page, actorFilter, actionFilter]
  )

  const { data, loading, error, refresh } = usePolling(fetchLogs, 10_000, [fetchLogs])

  // Expose refresh so parent can trigger after new entry
  if (onEntryCreated) onEntryCreated.current = refresh

  const applyFilters = (e) => {
    e.preventDefault()
    setPage(1)
    setActor(pendingActor)
    setAction(pendingAction)
  }
  const clearFilters = () => {
    setPendingActor(''); setPendingAction('')
    setActor(''); setAction(''); setPage(1)
  }

  const total     = data?.total ?? 0
  const items     = data?.items ?? []
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <section className="log-feed glass-card">
      <div className="log-feed__header">
        <div>
          <h2 className="section-title">Log Feed</h2>
          <p className="section-sub">{total} total entries · polling every 10s</p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={refresh} disabled={loading}>
          {loading ? <span className="spinner" /> : '↻'} Refresh
        </button>
      </div>

      {/* Filters */}
      <form className="log-feed__filters" onSubmit={applyFilters}>
        <input
          className="input"
          placeholder="Filter actor…"
          value={pendingActor}
          onChange={e => setPendingActor(e.target.value)}
        />
        <input
          className="input"
          placeholder="Filter action…"
          value={pendingAction}
          onChange={e => setPendingAction(e.target.value)}
        />
        <button type="submit" className="btn btn-primary btn-sm">Apply</button>
        {(actorFilter || actionFilter) && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
            Clear
          </button>
        )}
      </form>

      {/* Active filter chips */}
      {(actorFilter || actionFilter) && (
        <div className="filter-chips">
          {actorFilter  && <span className="chip">actor: <strong>{actorFilter}</strong></span>}
          {actionFilter && <span className="chip">action: <strong>{actionFilter}</strong></span>}
        </div>
      )}

      {error && (
        <div className="error-banner">⚠ {error}</div>
      )}

      {/* Table */}
      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Resource</th>
              <th>Timestamp</th>
              <th>Entry Hash</th>
              <th>Prev Hash</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 && !loading && (
              <tr>
                <td colSpan={7}>
                  <div className="empty-state">
                    <div className="icon">📋</div>
                    <div>No log entries yet</div>
                    <div className="text-sm text-muted">Use the form to append your first entry</div>
                  </div>
                </td>
              </tr>
            )}
            {items.map(entry => (
              <tr key={entry.index} className="fade-in">
                <td><span className="index-chip">{entry.index}</span></td>
                <td><span className="actor-text">{entry.actor}</span></td>
                <td><ActionBadge action={entry.action} /></td>
                <td className="resource-text">{entry.resource}</td>
                <td className="mono text-xs text-secondary">
                  {new Date(entry.timestamp).toLocaleString()}
                </td>
                <td>
                  {entry.entry_hash
                    ? <span className="hash-pill" title={entry.entry_hash}>{shortHash(entry.entry_hash)}</span>
                    : '—'}
                </td>
                <td>
                  {entry.prev_hash === '0'.repeat(64)
                    ? <span className="hash-pill genesis">genesis</span>
                    : <span className="hash-pill" title={entry.prev_hash}>{shortHash(entry.prev_hash)}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="pagination">
          <button className="btn btn-ghost btn-sm" onClick={() => setPage(p => Math.max(1, p-1))} disabled={page === 1}>
            ← Prev
          </button>
          <span className="page-info">Page {page} / {totalPages}</span>
          <button className="btn btn-ghost btn-sm" onClick={() => setPage(p => Math.min(totalPages, p+1))} disabled={page === totalPages}>
            Next →
          </button>
        </div>
      )}
    </section>
  )
}
