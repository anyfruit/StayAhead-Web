import React, { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import FileDropZone from '../components/FileDropZone'
import RiskChart from '../components/RiskChart'
import HorizontalBarChart from '../components/HorizontalBarChart'
import DataTable from '../components/DataTable'

export default function Score() {
  const { clientId } = useParams()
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

      const res = await api.post(`/api/clients/${clientId}/score/upload`, form, {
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
    <div className="mx-auto max-w-6xl px-4 py-8">
      <Link to={`/client/${clientId}`} className="text-sm text-slate-600 hover:underline">← Back to client</Link>
      <h1 className="text-2xl font-semibold text-slate-900 mt-2">Score</h1>
      <p className="text-slate-600 mt-1">Upload an unlabeled score snapshot (CSV or Excel) to generate risk + action list using the latest trained model.</p>

      <div className="mt-6">
        <FileDropZone multiple={false} onFiles={(fs) => setFile(fs[0])} />
        <div className="mt-3 text-sm text-slate-600">Selected: {file ? file.name : 'None'}</div>
      </div>

      <div className="mt-4 flex items-center gap-3">
        <button
          disabled={!file || loading}
          onClick={score}
          className="px-4 py-2 rounded-md bg-slate-900 text-white font-medium hover:bg-slate-800 disabled:opacity-60"
        >
          {loading ? 'Scoring…' : 'Score'}
        </button>

        {runId ? (
          <div className="text-sm text-slate-600">
            Run ID: <span className="font-mono">{runId}</span>
          </div>
        ) : null}
      </div>

      {err ? <div className="mt-4 text-sm text-red-600">{err}</div> : null}

      {result ? (
        <div className="mt-8 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <RiskChart data={result.chart_data?.risk_distribution} />
            <HorizontalBarChart title="Avg preserved value by level (action list)" data={result.chart_data?.avg_by_level} />
            <HorizontalBarChart title="Avg preserved value by department (action list)" data={result.chart_data?.avg_by_department} />
          </div>

          <div className="flex flex-wrap gap-2">
            <a
              className="px-3 py-2 rounded-md bg-slate-100 hover:bg-slate-200 text-sm"
              href={`${import.meta.env.VITE_API_BASE || ''}/api/clients/${clientId}/score/${runId}/download/action`}
            >
              Download action_list.csv
            </a>
            <a
              className="px-3 py-2 rounded-md bg-slate-100 hover:bg-slate-200 text-sm"
              href={`${import.meta.env.VITE_API_BASE || ''}/api/clients/${clientId}/score/${runId}/download/scored`}
            >
              Download scored_all_with_value_and_riskbands.csv
            </a>
          </div>

          <DataTable title="Action list (Top High-Risk)" rows={result.action_list} />
          <DataTable title="Scored dataset (preview: first 200 rows)" rows={result.scored_preview} />

          <div className="bg-white border rounded-xl p-4">
            <div className="font-medium">Debug</div>
            <pre className="mt-2 text-xs overflow-auto bg-slate-50 border rounded p-3">{JSON.stringify(result.debug, null, 2)}</pre>
          </div>
        </div>
      ) : null}
    </div>
  )
}
