import { useState, useCallback } from 'react'
import './ChainVisualizer.css'
import { usePolling } from '../hooks'
import { api } from '../api'

const CHAIN_PAGE = 30  // show last N blocks

function shortHash(h) {
  if (!h) return '?'
  if (h === '0'.repeat(64)) return '0'.repeat(8) + '…'
  return h.slice(0, 8) + '…' + h.slice(-4)
}

function Block({ entry, status, isLast }) {
  const [expanded, setExpanded] = useState(false)

  // status: 'valid' | 'broken' | 'unknown'
  const blockClass = `chain-block chain-block--${status}`

  return (
    <div className="chain-block-wrapper">
      <div className={blockClass} onClick={() => setExpanded(e => !e)}>
        <div className="block-header">
          <span className="block-index">#{entry.index}</span>
          {status === 'valid'   && <span className="block-status-icon">✓</span>}
          {status === 'broken'  && <span className="block-status-icon">✗</span>}
          {status === 'unknown' && <span className="block-status-icon">?</span>}
        </div>

        <div className="block-field">
          <span className="block-label">Actor</span>
          <span className="block-value">{entry.actor}</span>
        </div>
        <div className="block-field">
          <span className="block-label">Action</span>
          <span className="block-value block-action">{entry.action}</span>
        </div>
        <div className="block-field">
          <span className="block-label">Hash</span>
          <span className="block-value mono text-xs">{shortHash(entry.entry_hash)}</span>
        </div>
        <div className="block-field">
          <span className="block-label">Prev</span>
          <span className={`block-value mono text-xs ${entry.prev_hash === '0'.repeat(64) ? 'genesis' : ''}`}>
            {entry.prev_hash === '0'.repeat(64) ? 'GENESIS' : shortHash(entry.prev_hash)}
          </span>
        </div>

        {expanded && (
          <div className="block-expanded fade-in">
            <div className="expanded-row">
              <span className="block-label">Resource</span>
              <span className="block-value">{entry.resource}</span>
            </div>
            <div className="expanded-row">
              <span className="block-label">Timestamp</span>
              <span className="block-value mono text-xs">{new Date(entry.timestamp).toLocaleString()}</span>
            </div>
            <div className="expanded-row">
              <span className="block-label">Full hash</span>
              <span className="block-value mono text-xs hash-full">{entry.entry_hash}</span>
            </div>
            {Object.keys(entry.metadata || {}).length > 0 && (
              <div className="expanded-row">
                <span className="block-label">Meta</span>
                <span className="block-value mono text-xs">{JSON.stringify(entry.metadata)}</span>
              </div>
            )}
          </div>
        )}

        <div className="block-expand-hint">{expanded ? '▲' : '▼'}</div>
      </div>

      {/* Connector arrow */}
      {!isLast && (
        <div className={`chain-connector chain-connector--${status}`}>
          <div className="connector-line" />
          <div className="connector-arrow">→</div>
        </div>
      )}
    </div>
  )
}

export default function ChainVisualizer({ verifyResult }) {
  const fetchChain = useCallback(
    () => api.getLogs({ page: 1, pageSize: CHAIN_PAGE }),
    []
  )
  const { data, loading, error, refresh } = usePolling(fetchChain, 15_000, [])

  const entries = data?.items ?? []

  // Determine broken index from verify result
  const brokenIndex = (() => {
    if (!verifyResult) return null
    // Find the minimum first_broken_index across all nodes
    const broken = verifyResult.node_results
      .filter(n => !n.valid && n.first_broken_index != null)
      .map(n => n.first_broken_index)
    return broken.length ? Math.min(...broken) : null
  })()

  const getStatus = (entry) => {
    if (!verifyResult) return 'unknown'
    if (brokenIndex != null && entry.index >= brokenIndex) return 'broken'
    return 'valid'
  }

  return (
    <section className="chain-viz glass-card">
      <div className="chain-viz__header">
        <div>
          <h2 className="section-title">Chain Visualizer</h2>
          <p className="section-sub">
            {entries.length > 0
              ? `Showing ${entries.length} block${entries.length !== 1 ? 's' : ''}`
              : 'No blocks yet'}
            {brokenIndex != null && (
              <span className="broken-hint"> · 🔴 Chain broken at index {brokenIndex}</span>
            )}
            {verifyResult && brokenIndex == null && (
              <span className="valid-hint"> · 🟢 Chain intact</span>
            )}
          </p>
        </div>
        <div className="chain-legend">
          <span className="legend-item legend-valid">✓ Valid</span>
          <span className="legend-item legend-broken">✗ Broken</span>
          <span className="legend-item legend-unknown">? Not verified</span>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={refresh} disabled={loading}>
          {loading ? <span className="spinner" /> : '↻'} Refresh
        </button>
      </div>

      {error && <div className="error-banner">⚠ {error}</div>}

      {loading && entries.length === 0 && (
        <div className="empty-state">
          <span className="spinner spinner-lg" />
          <div>Loading chain…</div>
        </div>
      )}

      {!loading && entries.length === 0 && (
        <div className="empty-state">
          <div className="icon">⛓</div>
          <div>No blocks in the chain yet</div>
          <div className="text-sm text-muted">Append entries to see the chain visualized</div>
        </div>
      )}

      {entries.length > 0 && (
        <div className="chain-scroll">
          <div className="chain-track">
            {entries.map((entry, i) => (
              <Block
                key={entry.index}
                entry={entry}
                status={getStatus(entry)}
                isLast={i === entries.length - 1}
              />
            ))}
          </div>
        </div>
      )}
    </section>
  )
}
