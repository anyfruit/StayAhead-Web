import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'

export default function ClientHome() {
  const { clientId } = useParams()
  const [client, setClient] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => {
    async function load() {
      setErr(null)
      try {
        const res = await api.get(`/api/clients/${clientId}`)
        setClient(res.data)
      } catch (e) {
        setErr(e?.response?.data?.detail || 'Failed to load client')
      }
    }
    load()
  }, [clientId])

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link to="/" className="text-sm text-slate-600 hover:underline">← Back to clients</Link>
          <h1 className="text-2xl font-semibold text-slate-900 mt-2">{client?.name || 'Client'}</h1>
          <div className="text-slate-600 mt-1">Latest model: <span className="font-mono">{client?.latest_model_version || '—'}</span></div>
        </div>

        <div className="flex gap-2">
          <Link className="px-3 py-2 rounded-md bg-slate-900 text-white text-sm font-medium hover:bg-slate-800" to={`/client/${clientId}/train`}>Upload Labeled (Train)</Link>
          <Link className="px-3 py-2 rounded-md bg-slate-900 text-white text-sm font-medium hover:bg-slate-800" to={`/client/${clientId}/score`}>Upload Score (Predict)</Link>
          <Link className="px-3 py-2 rounded-md bg-slate-100 hover:bg-slate-200 text-sm font-medium" to={`/client/${clientId}/history`}>History</Link>
        </div>
      </div>

      {err ? <div className="mt-4 text-sm text-red-600">{err}</div> : null}

      <div className="mt-8 bg-white border rounded-xl p-6">
        <h2 className="font-medium">Workflow</h2>
        <ol className="list-decimal ml-5 mt-2 text-slate-700 space-y-1">
          <li>Upload one or more <b>labeled</b> snapshots to train (history accumulates over time).</li>
          <li>Upload an <b>unlabeled</b> score snapshot to generate risk + action list.</li>
          <li>Review charts, action list, and download outputs.</li>
        </ol>
      </div>
    </div>
  )
}
