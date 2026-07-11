import { useState } from 'react'
import './EntryForm.css'
import { api } from '../api'

const INITIAL = { actor: '', action: '', resource: '', metadata: '{}' }

const COMMON_ACTIONS = ['CREATE', 'READ', 'UPDATE', 'DELETE', 'APPROVE', 'REJECT', 'LOGIN', 'LOGOUT']

export default function EntryForm({ onSuccess }) {
  const [form, setForm]       = useState(INITIAL)
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState(null)
  const [lastEntry, setLast]  = useState(null)

  const set = (field) => (e) => setForm(f => ({ ...f, [field]: e.target.value }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)

    // Validate metadata JSON
    let metadata
    try {
      metadata = JSON.parse(form.metadata)
      if (typeof metadata !== 'object' || Array.isArray(metadata)) throw new Error()
    } catch {
      setError('Metadata must be a valid JSON object, e.g. {"key": "value"}')
      return
    }

    setLoading(true)
    try {
      const entry = await api.createLog({
        actor:    form.actor.trim(),
        action:   form.action.trim(),
        resource: form.resource.trim(),
        metadata,
      })
      setLast(entry)
      setForm(INITIAL)
      onSuccess?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="entry-form glass-card">
      <div className="entry-form__header">
        <div>
          <h2 className="section-title">Append Entry</h2>
          <p className="section-sub">POST /logs — writes to all 3 nodes in parallel</p>
        </div>
      </div>

      <form className="ef-form" onSubmit={handleSubmit}>
        <div className="ef-grid">
          <div className="form-group">
            <label className="label" htmlFor="ef-actor">Actor</label>
            <input
              id="ef-actor"
              className="input"
              placeholder="e.g. alice, system, audit-bot"
              value={form.actor}
              onChange={set('actor')}
              required
            />
          </div>

          <div className="form-group">
            <label className="label" htmlFor="ef-action">Action</label>
            <div className="action-row">
              <input
                id="ef-action"
                className="input"
                placeholder="CREATE, DELETE…"
                value={form.action}
                onChange={set('action')}
                list="action-datalist"
                required
              />
              <datalist id="action-datalist">
                {COMMON_ACTIONS.map(a => <option key={a} value={a} />)}
              </datalist>
            </div>
            <div className="action-chips">
              {COMMON_ACTIONS.slice(0, 6).map(a => (
                <button
                  key={a}
                  type="button"
                  className={`chip-btn ${form.action === a ? 'chip-btn--active' : ''}`}
                  onClick={() => setForm(f => ({ ...f, action: a }))}
                >
                  {a}
                </button>
              ))}
            </div>
          </div>

          <div className="form-group">
            <label className="label" htmlFor="ef-resource">Resource</label>
            <input
              id="ef-resource"
              className="input"
              placeholder="e.g. document:42, user:9"
              value={form.resource}
              onChange={set('resource')}
              required
            />
          </div>
        </div>

        <div className="form-group mt-2">
          <label className="label" htmlFor="ef-metadata">
            Metadata <span className="label-hint">(JSON object)</span>
          </label>
          <textarea
            id="ef-metadata"
            className="textarea"
            placeholder='{"dept": "finance", "reason": "quarterly audit"}'
            value={form.metadata}
            onChange={set('metadata')}
            rows={3}
          />
        </div>

        {error && <div className="ef-error">⚠ {error}</div>}

        <div className="ef-actions">
          <button
            type="submit"
            className="btn btn-success"
            disabled={loading || !form.actor || !form.action || !form.resource}
          >
            {loading ? <><span className="spinner" /> Appending…</> : <>⊕ Append to Chain</>}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => { setForm(INITIAL); setError(null); setLast(null) }}
          >
            Clear
          </button>
        </div>
      </form>

      {/* Success receipt */}
      {lastEntry && (
        <div className="ef-receipt fade-in">
          <div className="receipt-header">
            <span className="dot dot-green" />
            <strong>Entry #{lastEntry.index} appended successfully</strong>
          </div>
          <div className="receipt-grid">
            <div className="receipt-row">
              <span className="receipt-label">Entry Hash</span>
              <span className="receipt-value mono text-xs">{lastEntry.entry_hash}</span>
            </div>
            <div className="receipt-row">
              <span className="receipt-label">Prev Hash</span>
              <span className="receipt-value mono text-xs">
                {lastEntry.prev_hash === '0'.repeat(64) ? 'GENESIS' : lastEntry.prev_hash}
              </span>
            </div>
            <div className="receipt-row">
              <span className="receipt-label">Timestamp</span>
              <span className="receipt-value mono text-xs">{new Date(lastEntry.timestamp).toLocaleString()}</span>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
