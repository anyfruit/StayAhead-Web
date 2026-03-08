import React, { useEffect, useState } from 'react'
import { api } from '../api'
import { Link } from 'react-router-dom'

export default function History() {
  const [runs, setRuns] = useState([])
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    async function load() {
      const res = await api.get('/api/history')
      setRuns(res.data.runs || [])
    }
    load()
  }, [])

  async function openRun(id) {
    const res = await api.get(`/api/history/${id}`)
    setSelected(res.data)
  }

  const kindStyle = {
    train: { bg: '#eef2ff', color: '#4f46e5', label: '🧠 Train' },
    score: { bg: '#f0fdf4', color: '#15803d', label: '⚡ Score' },
  }

  return (
    <div className="page-wrapper">
      {/* Page header */}
      <div style={{ marginBottom: 24 }}>
        <div className="page-title">🕐 History</div>
        <div className="page-subtitle">Review previous training and scoring runs.</div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {/* Runs list */}
        <div className="content-card card-accent-purple" style={{ overflow: 'hidden' }}>
          <div className="content-card-header">
            Runs
            <span style={{ fontSize: 11, color: 'var(--text-xs)', fontWeight: 400 }}>
              {runs.length} total
            </span>
          </div>
          <div style={{ overflowY: 'auto', maxHeight: 480 }}>
            {runs.length === 0 ? (
              <div style={{ padding: '24px 16px', textAlign: 'center', fontSize: 13, color: 'var(--text-muted)' }}>
                No runs yet.
              </div>
            ) : runs.map(r => {
              const ks = kindStyle[r.kind] || { bg: '#f8fafc', color: '#475569', label: r.kind }
              const isActive = selected?.id === r.id
              return (
                <button
                  key={r.id}
                  style={{
                    width: '100%',
                    textAlign: 'left',
                    padding: '10px 16px',
                    borderBottom: '1px solid #f1f5f9',
                    background: isActive ? 'rgba(99,102,241,.06)' : 'transparent',
                    borderLeft: isActive ? '3px solid #6366f1' : '3px solid transparent',
                    cursor: 'pointer',
                    transition: 'background .12s',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 10,
                  }}
                  onClick={() => openRun(r.id)}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{
                      background: ks.bg,
                      color: ks.color,
                      fontSize: 11,
                      fontWeight: 700,
                      padding: '2px 8px',
                      borderRadius: 6,
                      flexShrink: 0,
                    }}>
                      {ks.label}
                    </span>
                    <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--text)' }}>
                      #{r.id}
                    </span>
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-xs)', whiteSpace: 'nowrap' }}>
                    {new Date(r.created_at).toLocaleString()}
                  </div>
                </button>
              )
            })}
          </div>
        </div>

        {/* Details panel */}
        <div className="content-card card-accent-blue" style={{ overflow: 'hidden' }}>
          <div className="content-card-header">
            Details
            {selected && (
              <span className="badge-chip badge-chip-slate">
                #{selected.id}
              </span>
            )}
          </div>
          {selected ? (
            <div style={{ padding: '14px 16px' }}>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 12 }}>
                <span style={{
                  background: kindStyle[selected.kind]?.bg || '#f8fafc',
                  color: kindStyle[selected.kind]?.color || '#475569',
                  fontSize: 12, fontWeight: 700,
                  padding: '3px 10px', borderRadius: 6,
                }}>
                  {kindStyle[selected.kind]?.label || selected.kind}
                </span>
                <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                  {new Date(selected.created_at).toLocaleString()}
                </span>
              </div>

              {selected.kind === 'train' ? (
                <pre style={{
                  fontSize: 11, overflow: 'auto',
                  background: '#f8fafc', border: '1px solid var(--border)',
                  borderRadius: 8, padding: '10px 12px',
                  color: 'var(--text-muted)',
                  maxHeight: 360,
                }}>
                  {JSON.stringify(selected.train_meta, null, 2)}
                </pre>
              ) : (
                <>
                  <pre style={{
                    fontSize: 11, overflow: 'auto',
                    background: '#f8fafc', border: '1px solid var(--border)',
                    borderRadius: 8, padding: '10px 12px',
                    color: 'var(--text-muted)',
                    maxHeight: 280, marginBottom: 12,
                  }}>
                    {JSON.stringify(selected.score_summary, null, 2)}
                  </pre>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    {selected.downloads?.action && (
                      <a
                        className="btn-secondary"
                        href={(import.meta.env.VITE_API_BASE || '') + selected.downloads.action}
                      >
                        📋 Download action
                      </a>
                    )}
                    {selected.downloads?.scored && (
                      <a
                        className="btn-secondary"
                        href={(import.meta.env.VITE_API_BASE || '') + selected.downloads.scored}
                      >
                        📊 Download scored
                      </a>
                    )}
                  </div>
                </>
              )}
            </div>
          ) : (
            <div style={{
              padding: '40px 16px',
              textAlign: 'center',
              fontSize: 13,
              color: 'var(--text-muted)',
            }}>
              <div style={{ fontSize: 28, marginBottom: 8 }}>👈</div>
              Click a run to view details
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
