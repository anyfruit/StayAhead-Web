import React, { useState } from 'react'
import { api } from '../api'
import FileDropZone from '../components/FileDropZone'
import RiskChart from '../components/RiskChart'
import HorizontalBarChart from '../components/HorizontalBarChart'
import DataTable from '../components/DataTable'
import WordCloud from '../components/WordCloud'
import DeptRiskHeatmap from '../components/DeptRiskHeatmap'
import FeatureImportanceChart from '../components/FeatureImportanceChart'
import RiskGauge from '../components/RiskGauge'
import RiskHistogram from '../components/RiskHistogram'

export default function Score() {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)
  const [runId, setRunId] = useState(null)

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
      setRunId(res.data?.run_id || null)
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Scoring failed')
    } finally {
      setLoading(false)
    }
  }

  const cd = result?.chart_data || {}
  const summary = cd.summary || {}

  return (
    <div className="page-wrapper">
      {/* Page header */}
      <div style={{ marginBottom: 24 }}>
        <div className="page-title">⚡ Score</div>
        <div className="page-subtitle">Upload an unlabeled snapshot CSV and generate risk scores + action list.</div>
      </div>

      {/* Upload card */}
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

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <button
          disabled={!file || loading}
          onClick={score}
          className="btn-primary-grad"
        >
          {loading ? (
            <><span className="spinner-sm" />Scoring…</>
          ) : '⚡ Run Score'}
        </button>

        {runId && (
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Run ID: <span style={{ fontFamily: 'monospace', color: 'var(--text)', fontWeight: 600 }}>{runId}</span>
          </div>
        )}
      </div>

      {err && (
        <div style={{
          background: '#fef2f2', border: '1px solid #fca5a5',
          borderRadius: 10, padding: '10px 14px',
          fontSize: 12, color: '#991b1b', marginBottom: 16,
        }}>⚠️ {err}</div>
      )}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

          {/* ── 1. Summary Gauge + Histogram ── */}
          <div>
            <div className="section-title">
              🎯 Overall Attrition Risk
              <span className="sub">summary of this snapshot</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div className="content-card card-accent-red" style={{ padding: '18px 20px' }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text)', marginBottom: 12 }}>
                  🔴 Risk Gauge
                </div>
                <RiskGauge summary={summary} />
              </div>
              <div className="content-card card-accent-amber" style={{ padding: '18px 20px' }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text)', marginBottom: 12 }}>
                  📊 Probability Distribution
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-xs)', marginBottom: 10 }}>
                  How employees spread across 0–1 attrition probability
                </div>
                <RiskHistogram data={cd.risk_score_histogram} />
              </div>
            </div>
          </div>

          {/* ── 2. Word Cloud ── */}
          {cd.driver_word_cloud?.length > 0 && (
            <div>
              <div className="section-title">
                ☁️ Attrition Drivers Word Cloud
                <span className="sub">frequency of departure drivers across employees</span>
              </div>
              <div className="content-card card-accent-purple" style={{ padding: '18px 20px' }}>
                <WordCloud data={cd.driver_word_cloud} />
              </div>
            </div>
          )}

          {/* ── 3. Heatmap ── */}
          {cd.dept_risk_heatmap?.departments?.length > 0 && (
            <div>
              <div className="section-title">
                🗺️ Department × Risk Band Matrix
                <span className="sub">how many employees in each risk level per department</span>
              </div>
              <div className="content-card card-accent-blue" style={{ padding: '18px 20px' }}>
                <DeptRiskHeatmap data={cd.dept_risk_heatmap} />
              </div>
            </div>
          )}

          {/* ── 4. Risk Distribution + Avg Value charts ── */}
          <div>
            <div className="section-title">
              📈 Risk & Value Analytics
              <span className="sub">from scored dataset</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12 }}>
              <div className="content-card card-accent-red" style={{ padding: 0, overflow: 'hidden' }}>
                <RiskChart data={cd.risk_distribution} />
              </div>
              <div className="content-card card-accent-sky" style={{ padding: 0, overflow: 'hidden' }}>
                <HorizontalBarChart title="Avg preserved value by level" data={cd.avg_by_level} />
              </div>
              <div className="content-card card-accent-purple" style={{ padding: 0, overflow: 'hidden' }}>
                <HorizontalBarChart title="Avg preserved value by department" data={cd.avg_by_department} />
              </div>
            </div>
          </div>

          {/* ── 5. Feature Importance ── */}
          {cd.global_feature_importance?.length > 0 && (
            <div>
              <div className="section-title">
                🧠 Global Feature Importance
                <span className="sub">what drives the model's predictions (gain-based)</span>
              </div>
              <div className="content-card card-accent-emerald" style={{ padding: '18px 20px' }}>
                <FeatureImportanceChart data={cd.global_feature_importance} />
              </div>
            </div>
          )}

          {/* ── 6. Downloads ── */}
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

          {/* ── 7. Action Table ── */}
          <DataTable title="Action list (Top High-Risk)" rows={result.action_list} />
          <DataTable title="Scored dataset (preview: first 200 rows)" rows={result.scored_preview} />

          {/* ── 8. Debug ── */}
          <details>
            <summary style={{
              cursor: 'pointer', fontSize: 12,
              fontWeight: 600, color: 'var(--text-muted)',
              padding: '6px 0',
            }}>
              🔧 Debug info
            </summary>
            <div className="content-card" style={{ padding: '14px 16px', marginTop: 8 }}>
              <pre style={{
                fontSize: 11, overflow: 'auto',
                background: '#f8fafc', border: '1px solid var(--border)',
                borderRadius: 8, padding: '10px 12px',
                color: 'var(--text-muted)',
              }}>{JSON.stringify(result.debug, null, 2)}</pre>
            </div>
          </details>

        </div>
      )}
    </div>
  )
}
