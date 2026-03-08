import React, { useState } from 'react'
import { api } from '../api'
import FileDropZone from '../components/FileDropZone'
import RiskChart from '../components/RiskChart'
import HorizontalBarChart from '../components/HorizontalBarChart'
import DataTable from '../components/DataTable'

export default function Score() {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)

  async function score() {
    setErr(null)
    setResult(null)
    setLoading(true)

    try {
      const form = new FormData()
      form.append('file', file)

      const res = await api.post('/api/score/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setResult(res.data)
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Scoring failed')
    } finally {
      setLoading(false)
    }
  }

  const runId = result?.run_id

  return (
    <div className="page-wrapper">
      {/* Page header */}
      <div style={{ marginBottom: 24 }}>
        <div className="page-title">⚡ Score</div>
        <div className="page-subtitle">Upload an unlabeled snapshot CSV and generate risk scores + action list.</div>
      </div>

      <div className="content-card card-accent-blue" style={{ padding: '20px 24px', marginBottom: 16 }}>
        <div className="section-title">
          📂 Upload Snapshot
          <span className="sub">CSV format, no labels required</span>
        </div>
        <FileDropZone multiple={false} onFiles={(fs) => setFile(fs[0])} />
        <div style={{ marginTop: 8, fontSize: 12, color: 'var(--text-muted)' }}>
          Selected: <span style={{ fontWeight: 600, color: 'var(--text)' }}>{file ? file.name : 'None'}</span>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
        <button
          disabled={!file || loading}
          onClick={score}
          className="btn-primary-grad"
        >
          {loading ? (
            <><span className="spinner-sm" />Scoring…</>
          ) : '⚡ Run Score'}
        </button>

        {runId ? (
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Run ID: <span style={{ fontFamily: 'monospace', color: 'var(--text)', fontWeight: 600 }}>{runId}</span>
          </div>
        ) : null}
      </div>

      {err ? (
        <div style={{
          background: '#fef2f2', border: '1px solid #fca5a5',
          borderRadius: 10, padding: '10px 14px',
          fontSize: 12, color: '#991b1b', marginBottom: 16,
        }}>⚠️ {err}</div>
      ) : null}

      {result ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Charts */}
          <div>
            <div className="section-title">📈 Risk Analysis</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12 }}>
              <div className="content-card card-accent-red" style={{ padding: 0, overflow: 'hidden' }}>
                <RiskChart data={result.chart_data?.risk_distribution} />
              </div>
              <div className="content-card card-accent-blue" style={{ padding: 0, overflow: 'hidden' }}>
                <HorizontalBarChart title="Avg preserved value by level (action list)" data={result.chart_data?.avg_by_level} />
              </div>
              <div className="content-card card-accent-purple" style={{ padding: 0, overflow: 'hidden' }}>
                <HorizontalBarChart title="Avg preserved value by department (action list)" data={result.chart_data?.avg_by_department} />
              </div>
            </div>
          </div>

          {/* Downloads */}
          <div className="content-card card-accent-emerald" style={{ padding: '16px 20px' }}>
            <div className="section-title">⬇️ Downloads</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              <a
                className="btn-secondary"
                href={`${import.meta.env.VITE_API_BASE || ''}/api/score/${runId}/download/action`}
              >
                📋 action_list.csv
              </a>
              <a
                className="btn-secondary"
                href={`${import.meta.env.VITE_API_BASE || ''}/api/score/${runId}/download/scored`}
              >
                📊 scored_all_with_value_and_riskbands.csv
              </a>
            </div>
          </div>

          <DataTable title="Action list (Top High-Risk)" rows={result.action_list} />
          <DataTable title="Scored dataset (preview: first 200 rows)" rows={result.scored_preview} />

          <div className="content-card" style={{ padding: '14px 16px' }}>
            <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--text)', marginBottom: 8 }}>🔧 Debug</div>
            <pre style={{
              fontSize: 11, overflow: 'auto',
              background: '#f8fafc', border: '1px solid var(--border)',
              borderRadius: 8, padding: '10px 12px',
              color: 'var(--text-muted)',
            }}>{JSON.stringify(result.debug, null, 2)}</pre>
          </div>
        </div>
      ) : null}
    </div>
  )
}
