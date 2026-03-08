import React, { useState } from 'react'
import { api } from '../api'
import FileDropZone from '../components/FileDropZone'

export default function Train() {
  const [files, setFiles] = useState([])
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)

  async function train() {
    setErr(null)
    setMeta(null)
    setLoading(true)

    try {
      const form = new FormData()
      for (const f of files) form.append('files', f)

      const res = await api.post('/api/train/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setMeta(res.data)
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Training failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page-wrapper">
      {/* Page header */}
      <div style={{ marginBottom: 24 }}>
        <div className="page-title">🧠 Train</div>
        <div className="page-subtitle">Upload labeled historical CSVs (one or multiple) to train your risk model.</div>
      </div>

      <div className="content-card card-accent-purple" style={{ padding: '20px 24px', marginBottom: 16 }}>
        <div className="section-title">
          📂 Upload Training Data
          <span className="sub">labeled CSV files</span>
        </div>
        <FileDropZone multiple onFiles={(fs) => setFiles(fs)} />
        <div style={{ marginTop: 8, fontSize: 12, color: 'var(--text-muted)' }}>
          Selected:{' '}
          <span style={{ fontWeight: 600, color: 'var(--text)' }}>
            {files.length ? files.map(f => f.name).join(', ') : 'None'}
          </span>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
        <button
          disabled={!files.length || loading}
          onClick={train}
          className="btn-primary-grad"
        >
          {loading ? (
            <><span className="spinner-sm" />Training…</>
          ) : '🧠 Start Training'}
        </button>
      </div>

      {err ? (
        <div style={{
          background: '#fef2f2', border: '1px solid #fca5a5',
          borderRadius: 10, padding: '10px 14px',
          fontSize: 12, color: '#991b1b', marginBottom: 16,
        }}>⚠️ {err}</div>
      ) : null}

      {meta ? (
        <div className="content-card card-accent-emerald" style={{ padding: '16px 20px' }}>
          <div className="section-title">
            ✅ Training Complete
          </div>
          <pre style={{
            fontSize: 11, overflow: 'auto',
            background: '#f8fafc', border: '1px solid var(--border)',
            borderRadius: 8, padding: '10px 12px',
            color: 'var(--text-muted)',
          }}>
            {JSON.stringify(meta, null, 2)}
          </pre>
        </div>
      ) : null}
    </div>
  )
}
