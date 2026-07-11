import { useState, useRef } from 'react'
import './App.css'
import StatusBar        from './components/StatusBar'
import LogFeed          from './components/LogFeed'
import ChainVisualizer  from './components/ChainVisualizer'
import VerifyPanel      from './components/VerifyPanel'
import EntryForm        from './components/EntryForm'

const TABS = [
  { id: 'feed',    label: '📋 Log Feed',        desc: 'Audit entries with live polling' },
  { id: 'chain',   label: '⛓ Chain Visualizer', desc: 'Visual hash-chain blocks' },
  { id: 'verify',  label: '🔍 Integrity Verify', desc: 'Cross-node tamper detection' },
  { id: 'append',  label: '⊕ Append Entry',     desc: 'Submit a new log entry' },
]

export default function App() {
  const [activeTab, setActiveTab]   = useState('feed')
  const [verifyResult, setVerify]   = useState(null)
  const feedRefreshRef              = useRef(null)

  const handleEntryCreated = () => {
    feedRefreshRef.current?.()
  }

  const handleVerifyResult = (result) => {
    setVerify(result)
  }

  return (
    <div className="app-shell">
      <StatusBar />

      {/* Tab bar */}
      <div className="tab-bar">
        {TABS.map(tab => (
          <button
            key={tab.id}
            className={`tab-btn ${activeTab === tab.id ? 'tab-btn--active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <span className="tab-label">{tab.label}</span>
            <span className="tab-desc">{tab.desc}</span>
          </button>
        ))}
      </div>

      {/* Main content */}
      <main className="app-main">
        {/* Log Feed */}
        <div className={`tab-panel ${activeTab === 'feed' ? 'tab-panel--active' : ''}`}>
          <LogFeed onEntryCreated={feedRefreshRef} />
        </div>

        {/* Chain Visualizer */}
        <div className={`tab-panel ${activeTab === 'chain' ? 'tab-panel--active' : ''}`}>
          <ChainVisualizer verifyResult={verifyResult} />
          {!verifyResult && (
            <div className="chain-hint glass-card">
              <span>💡</span>
              <span>
                Switch to <strong>Integrity Verify</strong> and click <em>Run Verify</em> to
                color-code blocks green (valid) or red (tampered).
              </span>
            </div>
          )}
        </div>

        {/* Verify Panel */}
        <div className={`tab-panel ${activeTab === 'verify' ? 'tab-panel--active' : ''}`}>
          <VerifyPanel onResult={handleVerifyResult} />
        </div>

        {/* Append Entry */}
        <div className={`tab-panel ${activeTab === 'append' ? 'tab-panel--active' : ''}`}>
          <EntryForm onSuccess={handleEntryCreated} />
        </div>
      </main>

      <footer className="app-footer">
        <span>AuditChain · SHA-256 hash-chain · 3-node replication · FastAPI backend</span>
        <span className="footer-sep">·</span>
        <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="footer-link">
          API Docs ↗
        </a>
      </footer>
    </div>
  )
}
