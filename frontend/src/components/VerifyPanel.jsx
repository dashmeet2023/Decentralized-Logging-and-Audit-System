import { useState } from 'react'
import './VerifyPanel.css'
import { api } from '../api'

export default function VerifyPanel({ onResult }) {
  const [loading, setLoading] = useState(false)
  const [result, setResult]   = useState(null)
  const [error, setError]     = useState(null)

  const runVerify = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.verify()
      setResult(data)
      onResult?.(data)     // lift result to parent for ChainVisualizer coloring
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const allValid   = result?.all_nodes_valid
  const agreement  = result?.nodes_in_agreement
  const nodeResults = result?.node_results ?? []

  return (
    <section className="verify-panel glass-card">
      <div className="verify-panel__header">
        <div>
          <h2 className="section-title">Integrity Verifier</h2>
          <p className="section-sub">Runs SHA-256 re-validation across all storage nodes</p>
        </div>

        <button
          className={`btn btn-sm ${loading ? 'btn-ghost' : 'btn-primary'} verify-btn`}
          onClick={runVerify}
          disabled={loading}
          id="verify-btn"
        >
          {loading
            ? <><span className="spinner" /> Verifying…</>
            : <><span className="verify-icon">🔍</span> Run Verify</>}
        </button>
      </div>

      {error && (
        <div className="vp-error">⚠ {error}</div>
      )}

      {result && (
        <div className="verify-results fade-in">
          {/* Summary badges */}
          <div className="summary-row">
            <div className="summary-card">
              <span className="summary-label">Chain Integrity</span>
              {allValid
                ? <span className="badge badge-valid">✓ All Nodes Valid</span>
                : <span className="badge badge-invalid">✗ Tampering Detected</span>}
            </div>
            <div className="summary-card">
              <span className="summary-label">Cross-Node Agreement</span>
              {agreement
                ? <span className="badge badge-valid">✓ Nodes in Sync</span>
                : <span className="badge badge-invalid">✗ Diverged</span>}
            </div>
            <div className="summary-card">
              <span className="summary-label">Checked at</span>
              <span className="summary-value mono text-xs">
                {new Date(result.timestamp).toLocaleTimeString()}
              </span>
            </div>
          </div>

          {/* Per-node table */}
          <div className="nodes-table-wrap">
            <table className="nodes-table">
              <thead>
                <tr>
                  <th>Node</th>
                  <th>Status</th>
                  <th>Entries</th>
                  <th>First Broken Index</th>
                  <th>Storage Path</th>
                </tr>
              </thead>
              <tbody>
                {nodeResults.map(node => (
                  <tr
                    key={node.node_id}
                    className={`node-row ${node.valid ? 'node-valid' : 'node-broken'}`}
                  >
                    <td>
                      <span className="node-id">
                        <span className={`dot ${node.valid ? 'dot-green' : 'dot-red'}`} />
                        Node {node.node_id}
                      </span>
                    </td>
                    <td>
                      {node.valid
                        ? <span className="badge badge-valid">✓ Valid</span>
                        : <span className="badge badge-invalid">✗ Tampered</span>}
                    </td>
                    <td>
                      <span className="mono text-sm">{node.total_entries}</span>
                    </td>
                    <td>
                      {node.first_broken_index != null
                        ? <span className="broken-index">#{node.first_broken_index}</span>
                        : <span className="text-muted text-sm">—</span>}
                    </td>
                    <td>
                      <span className="mono text-xs text-muted path-cell" title={node.path}>
                        {node.path}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {!allValid && (
            <div className="tamper-alert">
              <span className="tamper-icon">⚠️</span>
              <div>
                <strong>Tampering detected!</strong>
                {' '}One or more storage nodes have been modified outside the API.
                The intact replicas can be used to restore the authoritative chain.
              </div>
            </div>
          )}
        </div>
      )}

      {!result && !loading && (
        <div className="empty-state">
          <div className="icon">🔒</div>
          <div>Click <strong>Run Verify</strong> to validate the hash chain</div>
          <div className="text-sm text-muted">Results will also color-code the Chain Visualizer above</div>
        </div>
      )}
    </section>
  )
}
