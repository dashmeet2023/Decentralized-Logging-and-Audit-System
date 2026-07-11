import './StatusBar.css'
import { useStatus } from '../hooks'

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString()
}

export default function StatusBar() {
  const { data, loading, error } = useStatus()

  const passed = data?.last_check_passed
  const dotClass = loading || data == null
    ? 'dot dot-blue dot-pulse'
    : passed === true  ? 'dot dot-green dot-pulse'
    : passed === false ? 'dot dot-red dot-pulse'
    : 'dot dot-amber dot-pulse'

  const statusText = loading     ? 'Connecting…'
    : error                      ? 'Backend offline'
    : passed === true            ? 'All nodes valid'
    : passed === false           ? 'Integrity failure!'
    : 'Unknown'

  const statusColor = error      ? 'var(--accent-red)'
    : passed === false           ? 'var(--accent-red)'
    : passed === true            ? 'var(--accent-green)'
    : 'var(--text-secondary)'

  return (
    <header className="status-bar">
      <div className="status-bar__brand">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" className="brand-icon">
          <path d="M12 2L3 7v5c0 5.25 3.75 10.15 9 11.35C17.25 22.15 21 17.25 21 12V7L12 2z"
            fill="rgba(99,152,255,0.15)" stroke="#6398ff" strokeWidth="1.5" />
          <path d="M9 12l2 2 4-4" stroke="#22d3a4" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
        </svg>
        <span className="brand-name">AuditChain</span>
        <span className="brand-sub">Decentralized Audit Log</span>
      </div>

      <nav className="status-bar__nav">
        <span className="nav-stat">
          <span className="nav-stat__label">Nodes</span>
          <span className="nav-stat__value">{data?.node_count ?? '—'}</span>
        </span>
        <span className="nav-stat">
          <span className="nav-stat__label">Entries</span>
          <span className="nav-stat__value">{data?.total_entries ?? '—'}</span>
        </span>
        <span className="nav-stat">
          <span className="nav-stat__label">Last check</span>
          <span className="nav-stat__value">{fmt(data?.last_integrity_check)}</span>
        </span>
      </nav>

      <div className="status-bar__health">
        <span className={dotClass} />
        <span className="health-text" style={{ color: statusColor }}>
          {statusText}
        </span>
        {data && (
          <span className="uptime">
            up {Math.floor((data.uptime_seconds ?? 0) / 60)}m
          </span>
        )}
      </div>
    </header>
  )
}
